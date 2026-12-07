# audiobook-maker

把**你有权使用的**电子书（PDF，包括扫描版）做成有声书，并生成一个可以在手机上收听、会记住进度的播放网页。
Turn an e-book you have the rights to (PDF, scanned or not) into an audiobook plus a phone-friendly player page that remembers where you stopped.

**▶ 示例 / Demo:** https://helenchen0703-blip.github.io/audiobook-maker/
（四则伊索寓言，英文朗读 + 中文导读 / four Aesop fables, English narration with Chinese guides）

---

## 中文说明

### 能做什么

- **提取文字**：PDF 有文字层就直接读取；扫描版用 macOS 自带的 Vision 文字识别（中文、英文都可以）。
- **整理成正文**：去掉页眉、页脚、页码，把折行拼回段落（中文不加空格，英文修复断词），识别章节标题。
- **按章节拆分**：每章一个文本文件，文件名就是播放器里的章节名。
- **朗读成 MP3**：微软神经语音（edge-tts，自然，需要联网），或 macOS 自带语音（离线）。长章节自动分段合成，失败会重试，中断后可以接着做。
- **生成播放网页**：单个 HTML 加音频文件夹。支持倍速、定时关闭、锁屏控制、自动记进度；可以给每章配一段导读（摘要或学习笔记），选择“导读 + 正文”“只听正文”或“只听导读”。

### 需要准备

- macOS（第 1 步用到 PDFKit 和 Vision）
- Python 3、ffmpeg：`brew install ffmpeg`
- 用微软语音时：`pip install edge-tts`

### 步骤

```bash
# 1. PDF → 每页的文字和位置
swiftc -O scripts/extract_text.swift -o scripts/extract_text
scripts/extract_text 书.pdf work/pages --lang zh          # 英文书用 --lang en；强制识别加 --ocr

# 2. 看一页的行位置，决定页眉页脚的范围，再整理成正文
python3 scripts/clean_text.py work/pages --show 24
python3 scripts/clean_text.py work/pages work/book.txt --top 0.08 --bottom 0.92 --skip 1-6

# 3. 按章节拆分（检查 book.txt 里以 "## " 开头的标题行）
python3 scripts/split_chapters.py work/book.txt work/chapters

# 4. 朗读
python3 scripts/tts.py work/chapters work/audio --voice zh-CN-XiaoxiaoNeural
python3 scripts/tts.py work/chapters work/audio --engine say --voice Tingting   # 离线

# 5. 生成网页（book.json 写书名、作者、配色等，参考 demo/book.json）
python3 scripts/build_site.py --book book.json --chapters work/chapters --audio work/audio --out site
```

`site/` 文件夹可以直接用浏览器打开，或者放到任何静态网站托管上。

**小技巧**
- 识别错的字，可以写进一个 `错<TAB>对` 格式的文件，用 `--fixes` 统一替换。
- 章节名不对，直接改 `work/chapters` 里的文件名就行。
- 想加导读：在 `guides/` 里放和章节同名的 txt，用 `tts.py` 朗读到 `guide_audio/`，生成网页时加 `--guides guides --guide-audio guide_audio`。
- 检查朗读是否完整：中文正常语速大约每秒 4–5 个字，英文每秒 15–18 个字母。差太多的章节可能有一段合成失败了。

### 请注意版权

本项目只提供工具，**不包含任何书籍内容**。请只处理公有领域的作品，或你有权制作有声版本的书。
自己购买的书做成音频，只供自己私下收听；**不要把生成的音频或网页公开发布**，包括 GitHub Pages。

### 隐私

- edge-tts 不是微软官方 SDK。它调用 Edge 浏览器的“朗读”服务，文字会发送到微软服务器。介意的话请用 `--engine say`，全程不联网。
- 播放进度只保存在浏览器本地（localStorage），不会上传。

---

## English

### What it does

1. **`extract_text.swift`** reads each page's text and its position on the page. It uses the PDF's own text layer when there is one, and Apple Vision OCR for scanned pages. macOS only; nothing to install.
2. **`clean_text.py`** turns those pages into running text:
   - drops headers, footers and page numbers by their position on the page;
   - rejoins wrapped lines into paragraphs, with no spaces between Chinese characters and English hyphenation repaired;
   - marks larger-type lines as `## ` headings.
3. **`split_chapters.py`** writes one text file per chapter, splitting at headings that match a regex. The defaults cover 第X章 / 序 / 后记 and Chapter / Prologue / Epilogue.
4. **`tts.py`** reads each chapter aloud to MP3, with either engine:
   - Microsoft neural voices through edge-tts: natural, but online;
   - macOS `say`: offline.

   Text is cut into ~1500-character pieces. Each piece is retried on error, and a run that stops can be resumed.
5. **`build_site.py`** builds a static player: one `index.html` and an `audio/` folder. It has:
   - speed control and a sleep timer;
   - lock-screen controls through the Media Session API;
   - progress saved in the browser;
   - an optional per-chapter guide track (summary or study notes).

```bash
swiftc -O scripts/extract_text.swift -o scripts/extract_text
scripts/extract_text book.pdf work/pages --lang en
python3 scripts/clean_text.py work/pages --show 24
python3 scripts/clean_text.py work/pages work/book.txt --top 0.08 --bottom 0.92 --skip 1-6
python3 scripts/split_chapters.py work/book.txt work/chapters
python3 scripts/tts.py work/chapters work/audio --voice en-US-AndrewNeural
python3 scripts/build_site.py --book book.json --chapters work/chapters --audio work/audio --out site
```

Requirements: macOS, Python 3, ffmpeg, and `pip install edge-tts` for the online voices.

The demo in `docs/` is built from `demo/`:

```bash
python3 scripts/tts.py demo/chapters work/demo_audio --voice en-US-AndrewNeural
python3 scripts/tts.py demo/guides work/demo_guide_audio --voice zh-CN-XiaoxiaoNeural
python3 scripts/build_site.py --book demo/book.json --chapters demo/chapters --audio work/demo_audio \
    --guides demo/guides --guide-audio work/demo_guide_audio --out docs
```

### Copyright and privacy

- **No book content ships with this project.** Only use it on public-domain works or books you have the right to turn into audio.
- Audio made from a book you bought is for your own private listening. Don't publish it, and that includes GitHub Pages.
- **edge-tts is an unofficial client.** It sends your text to Microsoft's read-aloud service. Use `--engine say` to keep everything on your Mac.
- Listening progress is stored only in your browser's localStorage.

The demo fables are retold in our own words from Aesop, which is in the public domain. The Chinese guides are original.

## License

MIT
