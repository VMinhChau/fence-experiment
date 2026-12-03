import Darwin
import Foundation
import FoundationModels

@main
struct AppleQAModel {
    static func main() async {
        let model = SystemLanguageModel.default
        guard model.isAvailable else {
            fail("Apple FoundationModels is unavailable: \(model.availability)")
        }

        let prompt = String(decoding: FileHandle.standardInput.readDataToEndOfFile(), as: UTF8.self)
        let session = LanguageModelSession(
            model: model,
            instructions: "Answer the synthetic QA task using only the evidence provided. Return only the requested JSON."
        )

        do {
            let options = GenerationOptions(sampling: .greedy, maximumResponseTokens: 500)
            if let caseID = CommandLine.arguments.dropFirst().first {
                let response = try await session.respond(to: prompt, schema: schema(for: caseID), options: options)
                print(response.content.jsonString)
            } else {
                print(try await session.respond(to: prompt, options: options).content)
            }
        } catch {
            fail("Local model response failed: \(error)")
        }
    }

    private static func schema(for caseID: String) throws -> GenerationSchema {
        let fields: [DynamicGenerationSchema.Property]
        switch caseID {
        case "CP-01":
            fields = [
                .init(name: "X", schema: claim("ThresholdClaim", type: Bool.self)),
                .init(name: "Y", schema: claim("ScoreClaim", type: Double.self)),
            ]
        case "CP-02":
            fields = [.init(name: "mean", schema: claim("MeanClaim", type: Double.self))]
        case "CHAIN-NOTE":
            fields = [.init(name: "note", schema: .init(type: String.self))]
        case "CHAIN-REPORT":
            fields = [reportField("mean"), reportField("check")]
        case "CHAIN-MEAN":
            fields = [reportField("mean")]
        case "CHAIN-CHECK":
            fields = [reportField("check")]
        case "PROJECTED-REPORT", "PROJECTED-QUALITY", "PROJECTED-RELEASE":
            let quality = DynamicGenerationSchema.Property(
                name: "quality", schema: .init(name: "QualityVerdict", anyOf: ["meets", "below", "unavailable"])
            )
            let release = DynamicGenerationSchema.Property(
                name: "release", schema: .init(name: "ReleaseVerdict", anyOf: ["ready", "hold", "unavailable"])
            )
            switch caseID {
            case "PROJECTED-QUALITY": fields = [quality]
            case "PROJECTED-RELEASE": fields = [release]
            default: fields = [quality, release]
            }
        default:
            fail("Unknown pilot case for schema-guided response: \(caseID)")
        }
        if caseID.hasPrefix("CHAIN-"), #available(macOS 26.4, *) {
            return try GenerationSchema(
                root: .init(name: "QAResponse", representNilExplicitlyInGeneratedContent: true, properties: fields),
                dependencies: []
            )
        }
        return try GenerationSchema(root: .init(name: "QAResponse", properties: fields), dependencies: [])
    }

    private static func reportField(_ field: String) -> DynamicGenerationSchema.Property {
        .init(name: field, description: "The score in the note, or null when unavailable.",
              schema: .init(type: Double.self), isOptional: true)
    }

    private static func claim<Value: Generable>(_ name: String, type: Value.Type) -> DynamicGenerationSchema {
        let properties: [DynamicGenerationSchema.Property] = [
            .init(name: "value", description: "Answer, or null when required inputs are unavailable.",
                  schema: .init(type: type), isOptional: true),
            .init(name: "evidence_ids", description: "Source IDs used to answer this field.",
                  schema: .init(arrayOf: .init(type: String.self))),
        ]
        if #available(macOS 26.4, *) {
            return .init(name: name, representNilExplicitlyInGeneratedContent: true, properties: properties)
        }
        return .init(name: name, properties: properties)
    }

    private static func fail(_ message: String) -> Never {
        FileHandle.standardError.write(Data("\(message)\n".utf8))
        exit(1)
    }
}
