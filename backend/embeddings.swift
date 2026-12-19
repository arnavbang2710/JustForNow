// Batch the vocabulary so each draft needs only one local model load.
import Foundation
import NaturalLanguage

guard let model = NLEmbedding.wordEmbedding(for: .english) else { exit(1) }
let input = FileHandle.standardInput.readDataToEndOfFile()
let words = try JSONDecoder().decode([String].self, from: input)
var vectors = [String: [Double]]()
for word in words {
    vectors[word] = model.vector(for: word)
}
FileHandle.standardOutput.write(try JSONEncoder().encode(vectors))
