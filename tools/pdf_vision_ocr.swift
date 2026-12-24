// OCR страниц PDF встроенным в macOS Apple Vision, для печатного текста. Обычно вызывается из pdf_vision_ocr.py.
// Запуск: swift tools/pdf_vision_ocr.swift <файл.pdf> <первая_стр> <последняя_стр> [dpi=500] [языки=ru-RU,uk-UA,be-BY,pl-PL]
// Вывод: «=== стр. N / M ===» и строки сверху вниз; фрагменты одной строки соединяются слева направо.
import AppKit
import PDFKit
import Vision

struct Piece { let y, h, x, r: CGFloat; let t: String }

func ocr(_ page: PDFPage, _ dpi: CGFloat, _ langs: [String]) throws -> String {
    let box = page.bounds(for: .mediaBox), k = dpi / 72
    let img = page.thumbnail(of: NSSize(width: (box.width * k).rounded(), height: (box.height * k).rounded()), for: .mediaBox)
    guard let tiff = img.tiffRepresentation, let cg = NSBitmapImageRep(data: tiff)?.cgImage else { throw NSError(domain: "render", code: 1) }
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate; req.usesLanguageCorrection = true; req.recognitionLanguages = langs
    try VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
    // координаты Vision: 0…1, начало внизу слева
    let pieces = (req.results ?? []).compactMap { o -> Piece? in
        guard let c = o.topCandidates(1).first else { return nil }
        let b = o.boundingBox
        return Piece(y: 1 - b.midY, h: b.height, x: b.minX, r: b.maxX, t: c.string)
    }.sorted { $0.y < $1.y }
    var rows: [[Piece]] = []
    for p in pieces { // в ту же строку — только если фрагмент близок по высоте и не перекрывает уже взятые по ширине
        let i = rows.indices.suffix(3).first { rows[$0].allSatisfy { abs($0.y - p.y) < 0.5 * min($0.h, p.h) && (p.x >= $0.r - 0.01 || p.r <= $0.x + 0.01) } }
        if let i { rows[i].append(p) } else { rows.append([p]) }
    }
    return rows.map { $0.sorted { $0.x < $1.x }.map(\.t).joined(separator: " ") }.joined(separator: "\n")
}

let a = CommandLine.arguments
guard a.count > 3, let doc = PDFDocument(url: URL(fileURLWithPath: a[1])), let first = Int(a[2]), let last = Int(a[3]) else {
    FileHandle.standardError.write("не открыть PDF или нет номеров страниц\n".data(using: .utf8)!); exit(1)
}
let dpi = a.count > 4 ? CGFloat(Double(a[4])!) : 500
let langs = (a.count > 5 ? a[5] : "ru-RU,uk-UA,be-BY,pl-PL").components(separatedBy: ",")
for i in first...min(last, doc.pageCount) {
    try autoreleasepool { print("=== стр. \(i) / \(doc.pageCount) ===\n" + (try ocr(doc.page(at: i - 1)!, dpi, langs))) }
}
