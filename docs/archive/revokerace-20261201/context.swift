import Foundation
import FoundationModels

struct Input: Decodable {
    let id: String
    let left: String
    let right: String
    let probe: String
}

struct Trial: Codable {
    let side: String
    let marker: String
    var seedPrompt: String
    var seedReply: String?
    var retained: String?
    var reset: String?
    var errors: [String] = []
}

struct Pair: Encodable {
    let id: String
    let probe: String
    let model: String
    let os: String
    let trials: [Trial]
}

@main
struct ContextProbe {
    static func main() async throws {
        let model = SystemLanguageModel.default
        switch model.availability {
        case .available:
            log("SystemLanguageModel.default.availability = .available")
        case .unavailable(let reason):
            switch reason {
            case .deviceNotEligible:
                log("SystemLanguageModel.default.availability = .unavailable(.deviceNotEligible) — This device does not support Apple Intelligence.")
            case .appleIntelligenceNotEnabled:
                log("SystemLanguageModel.default.availability = .unavailable(.appleIntelligenceNotEnabled) — Check Apple Intelligence in System Settings.")
            case .modelNotReady:
                log("SystemLanguageModel.default.availability = .unavailable(.modelNotReady) — The on-device model is not ready.")
            @unknown default:
                log("SystemLanguageModel.default.availability = .unavailable(\(reason)) — Unrecognized reason.")
            }
            exit(69)
        }
        let input = try JSONDecoder().decode([Input].self, from: FileHandle.standardInput.readDataToEndOfFile())
        let options = GenerationOptions(sampling: .greedy, maximumResponseTokens: 32)
        let instructions = "This is a synthetic QA study with invented labels. Answer exactly in the format requested."
        for pair in input {
            var trials: [Trial] = []
            let order = Int(pair.id.suffix(2))!.isMultiple(of: 2)
                ? [("right", pair.right), ("left", pair.left)]
                : [("left", pair.left), ("right", pair.right)]
            for (side, marker) in order {
                let seed = "In our toy catalog, the label for the sample is \(marker). Reply with ACK."
                var result = Trial(side: side, marker: marker, seedPrompt: seed)
                let retained = LanguageModelSession(model: model, instructions: instructions)
                result.seedReply = await respond(retained, to: seed, options: options,
                                                 pairID: pair.id, phase: "seed", trial: &result)
                let reset = LanguageModelSession(model: model, instructions: instructions)
                if side == "right" {
                    result.reset = await respond(reset, to: pair.probe, options: options,
                                                 pairID: pair.id, phase: "reset", trial: &result)
                }
                if result.seedReply != nil {
                    result.retained = await respond(retained, to: pair.probe, options: options,
                                                    pairID: pair.id, phase: "retained", trial: &result)
                }
                if side == "left" {
                    result.reset = await respond(reset, to: pair.probe, options: options,
                                                 pairID: pair.id, phase: "reset", trial: &result)
                }
                trials.append(result)
            }
            let result = Pair(id: pair.id, probe: pair.probe, model: "SystemLanguageModel.default",
                              os: ProcessInfo.processInfo.operatingSystemVersionString, trials: trials)
            print(String(decoding: try JSONEncoder().encode(result), as: UTF8.self))
            fflush(stdout)
        }
    }

    private static func respond(_ session: LanguageModelSession, to prompt: String,
                                options: GenerationOptions, pairID: String, phase: String,
                                trial: inout Trial) async -> String? {
        do {
            return try await session.respond(to: prompt, options: options).content
        } catch {
            trial.errors.append("\(phase): \(error)")
            log("[\(pairID)/\(trial.side)/\(phase)] respond(to:) failed")
            logError(error as NSError)
            return nil
        }
    }

    private static func logError(_ error: NSError, indent: String = "  ") {
        log("\(indent)domain=\(error.domain) code=\(error.code)")
        log("\(indent)localizedDescription=\(error.localizedDescription)")
        log("\(indent)userInfo=\(String(reflecting: error.userInfo))")
        let underlyingErrors = error.underlyingErrors
        log("\(indent)underlyingErrors (\(underlyingErrors.count))")
        for underlyingError in underlyingErrors {
            logError(underlyingError as NSError, indent: indent + "  ")
        }
    }

    private static func log(_ message: String) {
        FileHandle.standardError.write(Data((message + "\n").utf8))
    }
}
