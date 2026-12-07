// Step 1: PDF -> one JSON file per page with every text line and its position.
//
// Uses the PDF's own text layer when it has one; otherwise (or with --ocr)
// renders each page and runs Apple's Vision OCR. macOS only, no installs needed.
//
//   swiftc -O scripts/extract_text.swift -o scripts/extract_text
//   scripts/extract_text book.pdf work/pages --lang zh        # Chinese (with English)
//   scripts/extract_text book.pdf work/pages --lang en --ocr  # force OCR
//
// Output: work/pages/001.json = {"page":1,"source":"text|ocr","lines":[{"t","x","y","w","h"}]}
// Coordinates are fractions of the page, origin at the top-left.

import AppKit
import PDFKit
import Vision

var args = Array(CommandLine.arguments.dropFirst())
func flag(_ name: String) -> Bool {
    if let i = args.firstIndex(of: name) { args.remove(at: i); return true }
    return false
}
func option(_ name: String, _ fallback: String) -> String {
    if let i = args.firstIndex(of: name), i + 1 < args.count {
        let v = args[i + 1]; args.removeSubrange(i...(i + 1)); return v
    }
    return fallback
}
let forceOCR = flag("--ocr")
let lang = option("--lang", "zh")
let firstPage = Int(option("--first", "1")) ?? 1
let lastOpt = Int(option("--last", "0")) ?? 0
guard args.count == 2, let doc = PDFDocument(url: URL(fileURLWithPath: args[0])) else {
    FileHandle.standardError.write("usage: extract_text <book.pdf> <outdir> [--lang zh|en] [--ocr] [--first N] [--last N]\n".data(using: .utf8)!)
    exit(1)
}
let outdir = args[1]
try? FileManager.default.createDirectory(atPath: outdir, withIntermediateDirectories: true)
let languages = lang == "en" ? ["en-US"] : ["zh-Hans", "en-US"]
let lastPage = lastOpt > 0 ? min(lastOpt, doc.pageCount) : doc.pageCount

func textLayerLines(_ page: PDFPage) -> [[String: Any]] {
    let box = page.bounds(for: .mediaBox)
    guard let sel = page.selection(for: box) else { return [] }
    var out: [[String: Any]] = []
    for line in sel.selectionsByLine() {
        guard let s = line.string?.trimmingCharacters(in: .whitespacesAndNewlines), !s.isEmpty else { continue }
        let b = line.bounds(for: page)
        out.append(["t": s, "x": (b.minX - box.minX) / box.width, "y": 1 - (b.maxY - box.minY) / box.height,
                    "w": b.width / box.width, "h": b.height / box.height])
    }
    return out
}

func render(_ page: PDFPage, scale: CGFloat) -> CGImage {
    let r = page.bounds(for: .mediaBox)
    let w = Int(r.width * scale), h = Int(r.height * scale)
    let ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0,
                        space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    ctx.setFillColor(.white); ctx.fill(CGRect(x: 0, y: 0, width: w, height: h))
    ctx.scaleBy(x: scale, y: scale)
    page.draw(with: .mediaBox, to: ctx)
    return ctx.makeImage()!
}

func ocrLines(_ page: PDFPage) -> [[String: Any]] {
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.recognitionLanguages = languages
    req.usesLanguageCorrection = true
    try? VNImageRequestHandler(cgImage: render(page, scale: 3), options: [:]).perform([req])
    var out: [[String: Any]] = []
    for o in req.results ?? [] {
        guard let c = o.topCandidates(1).first else { continue }
        let b = o.boundingBox
        out.append(["t": c.string, "x": b.minX, "y": 1 - b.maxY, "w": b.width, "h": b.height])
    }
    return out
}

var usedOCR = 0
for p in firstPage...lastPage {
    autoreleasepool {
        let page = doc.page(at: p - 1)!
        var lines = forceOCR ? [] : textLayerLines(page)
        let chars = lines.reduce(0) { $0 + (($1["t"] as? String)?.count ?? 0) }
        var source = "text"
        if forceOCR || chars < 20 { lines = ocrLines(page); source = "ocr"; usedOCR += 1 }
        let data = try! JSONSerialization.data(withJSONObject: ["page": p, "source": source, "lines": lines])
        try! data.write(to: URL(fileURLWithPath: String(format: "%@/%03d.json", outdir, p)))
        if p % 20 == 0 { print("page \(p)/\(lastPage)") }
    }
}
print("done: pages \(firstPage)-\(lastPage), OCR used on \(usedOCR)")
