#!/bin/bash

# Script to convert supplementary_info.md to PDF
# Requires: pandoc, pdflatex, and various LaTeX packages

set -e  # Exit on error

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
MANUSCRIPT_DIR="$SCRIPT_DIR/manuscript"
INPUT_FILE="$MANUSCRIPT_DIR/supplementary_info.md"
OUTPUT_FILE="$MANUSCRIPT_DIR/supplementary_info.pdf"

echo "Converting supplementary_info.md to PDF..."
echo "Input: $INPUT_FILE"
echo "Output: $OUTPUT_FILE"

# Check if input file exists
if [ ! -f "$INPUT_FILE" ]; then
    echo "Error: Input file not found: $INPUT_FILE"
    exit 1
fi

# Method 1: Using pandoc (recommended)
if command -v pandoc &> /dev/null; then
    echo "Using pandoc for conversion..."

    pandoc "$INPUT_FILE" -o "$OUTPUT_FILE" \
        --pdf-engine=xelatex \
        --variable geometry:margin=1in \
        --variable fontsize=11pt \
        --variable colorlinks=true \
        --variable linkcolor=blue \
        --variable urlcolor=blue \
        --variable toclinkcolor=blue \
        --toc \
        --toc-depth=3 \
        --number-sections \
        --highlight-style=tango \
        --template=eisvogel \
        || {
        echo "Pandoc conversion failed. Trying alternative method..."
        rm -f "$OUTPUT_FILE"
    }

    if [ -f "$OUTPUT_FILE" ]; then
        echo "✓ Successfully created PDF using pandoc: $OUTPUT_FILE"
        ls -lh "$OUTPUT_FILE"
        exit 0
    fi
fi

# Method 2: Using markdown2pdf via Python
if command -p python3 &> /dev/null; then
    echo "Trying Python-based conversion..."

    python3 << 'EOF'
import markdown
import pdfkit
from pathlib import Path

md_file = Path("$(echo "$INPUT_FILE")")
pdf_file = Path("$(echo "$OUTPUT_FILE")")

if not md_file.exists():
    print(f"Error: {md_file} not found")
    exit(1)

try:
    with open(md_file, 'r', encoding='utf-8') as f:
        md_content = f.read()

    html_content = markdown.markdown(
        md_content,
        extensions=['tables', 'fenced_code', 'toc', 'nl2br', 'sane_lists']
    )

    options = {
        'encoding': 'UTF-8',
        'margin-top': '0.75in',
        'margin-right': '0.75in',
        'margin-bottom': '0.75in',
        'margin-left': '0.75in',
        'enable-local-file-access': None
    }

    pdfkit.from_string(html_content, str(pdf_file), options=options)
    print(f"✓ Successfully created PDF: {pdf_file}")
except Exception as e:
    print(f"Python conversion failed: {e}")
    exit(1)
EOF

    if [ $? -eq 0 ]; then
        echo "✓ Successfully created PDF using Python: $OUTPUT_FILE"
        ls -lh "$OUTPUT_FILE"
        exit 0
    fi
fi

# Method 3: Manual instructions
echo ""
echo "==========================================="
echo "Automatic conversion failed."
echo "Please use one of these manual methods:"
echo "==========================================="
echo ""
echo "Method 1: Online converters (easiest)"
echo "  1. Visit: https://www.markdowntopdf.com/"
echo "  2. Upload: $INPUT_FILE"
echo "  3. Download and save as: $OUTPUT_FILE"
echo ""
echo "Method 2: VS Code (if installed)"
echo "  1. Open supplementary_info.md in VS Code"
echo "  2. Install 'Markdown PDF' extension"
echo "  3. Press: Ctrl+Shift+P -> 'Markdown PDF: Export (pdf)'"
echo ""
echo "Method 3: Typora (commercial)"
echo "  1. Open supplementary_info.md in Typora"
echo "  2. File -> Export -> PDF"
echo ""
echo "Method 4: Pandoc command line"
echo "  cd $MANUSCRIPT_DIR"
echo "  pandoc supplementary_info.md -o supplementary_info.pdf \\"
echo "    --pdf-engine=xelatex --toc --number-sections"
echo ""
exit 1
