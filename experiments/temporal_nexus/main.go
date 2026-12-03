// Run a local Temporal Nexus cancellation pilot with a separate file recording
// the actual effect of a sample Activity.
package main

import (
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"log"
	"net"
	"os"
	"path/filepath"
	"strconv"
	"sync"
	"time"

	"github.com/nexus-rpc/sdk-go/nexus"
	enums "go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/temporalnexus"
	"go.temporal.io/sdk/worker"
	"go.temporal.io/sdk/workflow"
)

const (
	callerQueue  = "fence-caller"
	handlerQueue = "fence-handler"
	endpoint     = "fence-pilot"
	serviceName  = "fence-pilot"
	operationID  = "record-document"
)

func callerWorkflow(ctx workflow.Context, effectID string) (string, error) {
	nexusClient := workflow.NewNexusClient(endpoint, serviceName)
	result := nexusClient.ExecuteOperation(ctx, operationID, effectID, workflow.NexusOperationOptions{
		ScheduleToCloseTimeout: 2 * time.Minute,
		CancellationType:       workflow.NexusOperationCancellationTypeWaitCompleted,
	})
	// Wait for the operation result even after the caller receives a cancellation.
	waitCtx, cancel := workflow.NewDisconnectedContext(ctx)
	defer cancel()
	var value string
	err := result.Get(waitCtx, &value)
	if ctx.Err() != nil && temporal.IsCanceledError(err) {
		return "", temporal.NewCanceledError()
	}
	return value, err
}

func handlerWorkflow(ctx workflow.Context, effectID string) (string, error) {
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: 2 * time.Minute,
		HeartbeatTimeout:    10 * time.Second,
		WaitForCancellation: true,
		RetryPolicy:         &temporal.RetryPolicy{MaximumAttempts: 1},
	})
	err := workflow.ExecuteActivity(ctx, "recordDocument", effectID).Get(ctx, nil)
	return "recorded", err
}

type marker struct {
	Kind   string `json:"kind"`
	At     string `json:"at"`
	Effect string `json:"effect,omitempty"`
}

type fixture struct {
	mu      sync.Mutex
	file    *os.File
	ready   chan struct{}
	write   chan struct{}
	written chan struct{}
	finish  chan struct{}
}

func (f *fixture) record(kind, effect string) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	row := marker{Kind: kind, At: time.Now().UTC().Format(time.RFC3339Nano), Effect: effect}
	if err := json.NewEncoder(f.file).Encode(row); err != nil {
		return err
	}
	return f.file.Sync()
}

func (f *fixture) activity(ctx context.Context, effectID string) error {
	activity.RecordHeartbeat(ctx)
	if err := f.record("activity_ready", ""); err != nil {
		return err
	}
	close(f.ready)
	ticker := time.NewTicker(100 * time.Millisecond)
	defer ticker.Stop()

	await := func(ready <-chan struct{}) error {
		for {
			select {
			case <-ctx.Done():
				return temporal.NewCanceledError()
			case <-ticker.C:
				activity.RecordHeartbeat(ctx)
			case <-ready:
				return nil
			}
		}
	}
	if err := await(f.write); err != nil {
		return err
	}
	if err := f.record("document_written", effectID); err != nil {
		return err
	}
	close(f.written)
	return await(f.finish)
}

type event struct {
	ID   int64  `json:"id"`
	Kind string `json:"kind"`
	At   string `json:"at"`
}

func history(ctx context.Context, c client.Client, id, run string) ([]event, error) {
	iter := c.GetWorkflowHistory(ctx, id, run, false, enums.HISTORY_EVENT_FILTER_TYPE_ALL_EVENT)
	var events []event
	for iter.HasNext() {
		row, err := iter.Next()
		if err != nil {
			return nil, err
		}
		events = append(events, event{
			ID: row.GetEventId(), Kind: row.GetEventType().String(),
			At: row.GetEventTime().AsTime().UTC().Format(time.RFC3339Nano),
		})
	}
	return events, nil
}

func waitForNexusStart(ctx context.Context, c client.Client, run client.WorkflowRun) error {
	ticker := time.NewTicker(100 * time.Millisecond)
	defer ticker.Stop()
	for {
		events, err := history(ctx, c, run.GetID(), run.GetRunID())
		if err != nil {
			return err
		}
		for _, row := range events {
			if row.Kind == "NexusOperationStarted" {
				return nil
			}
		}
		select {
		case <-ctx.Done():
			return errors.New("Nexus operation start was not observed before the deadline")
		case <-ticker.C:
		}
	}
}

func waitSignal(ctx context.Context, loaded <-chan struct{}, title string) error {
	select {
	case <-loaded:
		return nil
	case <-ctx.Done():
		return fmt.Errorf("%s: %w", title, ctx.Err())
	}
}

type observation struct {
	Name           string   `json:"name"`
	CallerStatus   string   `json:"caller_status"`
	HandlerStatus  string   `json:"handler_status"`
	CallerHistory  []event  `json:"caller_history"`
	HandlerHistory []event  `json:"handler_history"`
	Ledger         []marker `json:"ledger"`
}

func closeAndRead(ctx context.Context, c client.Client, id string) (string, []event, error) {
	// Canceled and terminated executions return errors from Get. Describe and
	// history below record the server's authoritative closure state.
	_ = c.GetWorkflow(ctx, id, "").Get(ctx, nil)
	desc, err := c.DescribeWorkflowExecution(ctx, id, "")
	if err != nil {
		return "", nil, err
	}
	info := desc.GetWorkflowExecutionInfo()
	if info.GetCloseTime() == nil || !info.GetCloseTime().IsValid() {
		return "", nil, fmt.Errorf("workflow %s did not close", id)
	}
	rows, err := history(ctx, c, id, info.GetExecution().GetRunId())
	return info.GetStatus().String(), rows, err
}

func runCase(ctx context.Context, caller, handler client.Client, f *fixture, name string) (observation, error) {
	result := observation{Name: name}
	id := fmt.Sprintf("%s-%d", name, time.Now().UnixNano())
	callerID := "caller-" + id
	workerRun, err := caller.ExecuteWorkflow(ctx, client.StartWorkflowOptions{ID: callerID, TaskQueue: callerQueue}, callerWorkflow, id)
	if err != nil {
		return result, err
	}
	if err := waitForNexusStart(ctx, caller, workerRun); err != nil {
		return result, err
	}
	if err := waitSignal(ctx, f.ready, "activity ready"); err != nil {
		return result, err
	}
	if name == "complete" || name == "cancel_after_write" {
		close(f.write)
		if err := waitSignal(ctx, f.written, "document written"); err != nil {
			return result, err
		}
	}
	if name == "complete" {
		close(f.finish)
	} else {
		if err := f.record("stop_requested", ""); err != nil {
			return result, err
		}
		if name == "terminate_caller" {
			err = caller.TerminateWorkflow(ctx, callerID, workerRun.GetRunID(), "pilot control")
		} else {
			err = caller.CancelWorkflow(ctx, callerID, workerRun.GetRunID())
		}
		if err != nil {
			return result, err
		}
		if err := f.record("stop_request_returned", ""); err != nil {
			return result, err
		}
	}
	result.CallerStatus, result.CallerHistory, err = closeAndRead(ctx, caller, callerID)
	if err != nil {
		return result, err
	}
	if err := f.record("caller_closed_observed", ""); err != nil {
		return result, err
	}
	if name == "terminate_caller" {
		close(f.write)
		if err := waitSignal(ctx, f.written, "handler completes despite caller termination"); err != nil {
			return result, err
		}
		close(f.finish)
	}
	result.HandlerStatus, result.HandlerHistory, err = closeAndRead(ctx, handler, "handler-"+id)
	if err != nil {
		return result, err
	}
	if err := f.record("handler_closed_observed", ""); err != nil {
		return result, err
	}
	saved, err := os.Open(f.file.Name())
	if err != nil {
		return result, err
	}
	defer saved.Close()
	decoder := json.NewDecoder(saved)
	for {
		var row marker
		err := decoder.Decode(&row)
		if errors.Is(err, io.EOF) {
			break
		}
		if err != nil {
			return result, err
		}
		result.Ledger = append(result.Ledger, row)
	}
	return result, nil
}

func run(address, output string) error {
	caller, err := client.Dial(client.Options{HostPort: address, Namespace: callerQueue, Identity: "fence-caller"})
	if err != nil {
		return err
	}
	defer caller.Close()
	handler, err := client.Dial(client.Options{HostPort: address, Namespace: handlerQueue, Identity: "fence-handler"})
	if err != nil {
		return err
	}
	defer handler.Close()
	scratch, err := os.MkdirTemp("", "fence-nexus-ledger-")
	if err != nil {
		return err
	}
	defer os.RemoveAll(scratch)

	operation := temporalnexus.NewWorkflowRunOperation(operationID, handlerWorkflow,
		func(_ context.Context, id string, _ nexus.StartOperationOptions) (client.StartWorkflowOptions, error) {
			return client.StartWorkflowOptions{ID: "handler-" + id, TaskQueue: handlerQueue}, nil
		})
	service := nexus.NewService(serviceName)
	if err := service.Register(operation); err != nil {
		return err
	}
	callerWorker := worker.New(caller, callerQueue, worker.Options{})
	callerWorker.RegisterWorkflow(callerWorkflow)
	if err := callerWorker.Start(); err != nil {
		return err
	}
	defer callerWorker.Stop()

	var results []observation
	for _, name := range []string{"complete", "cancel_before_write", "cancel_after_write", "terminate_caller"} {
		file, err := os.Create(filepath.Join(scratch, name+".jsonl"))
		if err != nil {
			return err
		}
		f := &fixture{file: file, ready: make(chan struct{}), write: make(chan struct{}),
			written: make(chan struct{}), finish: make(chan struct{})}
		handlerWorker := worker.New(handler, handlerQueue, worker.Options{
			MaxHeartbeatThrottleInterval: 250 * time.Millisecond,
		})
		handlerWorker.RegisterWorkflow(handlerWorkflow)
		handlerWorker.RegisterActivityWithOptions(f.activity, activity.RegisterOptions{Name: "recordDocument"})
		handlerWorker.RegisterNexusService(service)
		if err := handlerWorker.Start(); err != nil {
			file.Close()
			return err
		}
		ctx, cancel := context.WithTimeout(context.Background(), 25*time.Second)
		result, runErr := runCase(ctx, caller, handler, f, name)
		cancel()
		handlerWorker.Stop()
		closeErr := file.Close()
		if runErr != nil {
			return fmt.Errorf("%s: %w", name, runErr)
		}
		if closeErr != nil {
			return closeErr
		}
		results = append(results, result)
	}
	data, err := json.MarshalIndent(results, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(output, append(data, '\n'), 0644)
}

func main() {
	port := flag.Int("port", 17233, "local Temporal development server port")
	output := flag.String("output", "observations.json", "output path for observed histories and ledger")
	flag.Parse()
	if err := run(net.JoinHostPort("127.0.0.1", strconv.Itoa(*port)), *output); err != nil {
		log.Fatal(err)
	}
}
