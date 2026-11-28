import Foundation
import PDFKit

func fail(_ message: String) -> Never {
    FileHandle.standardError.write(Data((message + "\n").utf8))
    exit(2)
}

guard CommandLine.arguments.count == 2,
      let document = PDFDocument(url: URL(fileURLWithPath: CommandLine.arguments[1])),
      !document.isLocked else {
    fail("Choose a readable PDF that is not password locked.")
}
guard (1...25).contains(document.pageCount) else {
    fail("Document review supports 1 to 25 PDF pages.")
}
let pages = (0..<document.pageCount).map { document.page(at: $0)?.string ?? "" }
do {
    let data = try JSONEncoder().encode(pages)
    FileHandle.standardOutput.write(data)
} catch {
    fail("Could not encode extracted PDF text.")
}
