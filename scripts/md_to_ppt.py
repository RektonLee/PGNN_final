#!/usr/bin/env python3
"""
Convert Markdown file to PowerPoint presentation.
Preserves images and formats content appropriately.
"""

import re
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor


def add_title_slide(prs, title, subtitle=""):
    """Add a title slide."""
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    shapes = slide.shapes

    # Title
    title_shape = shapes.title
    title_shape.text = title

    # Subtitle
    if subtitle and shapes.placeholders[1]:
        subtitle_shape = shapes.placeholders[1]
        subtitle_shape.text = subtitle

    return slide


def add_content_slide(prs, title, content_lines, image_path=None):
    """Add a content slide with optional image."""
    slide = prs.slides.add_slide(prs.slide_layouts[5])  # Blank layout

    # Add title
    left = Inches(0.5)
    top = Inches(0.5)
    width = Inches(9)
    height = Inches(0.8)

    title_box = slide.shapes.add_textbox(left, top, width, height)
    title_frame = title_box.text_frame
    title_frame.text = title

    # Format title
    title_para = title_frame.paragraphs[0]
    title_para.font.size = Pt(32)
    title_para.font.bold = True
    title_para.font.color.rgb = RGBColor(0, 0, 0)

    # Add content and/or image
    if image_path and Path(image_path).exists():
        # Add image on the right side
        img_left = Inches(5.5)
        img_top = Inches(1.5)
        img_width = Inches(4)

        try:
            slide.shapes.add_picture(str(image_path), img_left, img_top, width=img_width)
            content_left = Inches(0.5)
            content_width = Inches(4.5)
        except:
            # If image fails, use full width for content
            content_left = Inches(0.5)
            content_width = Inches(9)
            img_left = None
    else:
        content_left = Inches(0.5)
        content_width = Inches(9)
        img_left = None

    # Add content text
    if content_lines:
        content_top = Inches(1.5)
        content_height = Inches(5)

        content_box = slide.shapes.add_textbox(content_left, content_top, content_width, content_height)
        content_frame = content_box.text_frame
        content_frame.word_wrap = True

        for i, line in enumerate(content_lines):
            if i > 0:
                content_frame.add_paragraph()
            para = content_frame.paragraphs[i]
            para.text = line
            para.font.size = Pt(18)
            para.space_after = Pt(10)

            # Format bullet points
            if line.startswith('- '):
                para.level = 0
                para.text = line[2:]
            elif line.startswith('  - '):
                para.level = 1
                para.text = line[4:]
            elif line.startswith('    - '):
                para.level = 2
                para.text = line[6:]

    return slide


def add_table_slide(prs, title, table_data):
    """Add a slide with a table."""
    slide = prs.slides.add_slide(prs.slide_layouts[5])

    # Add title
    left = Inches(0.5)
    top = Inches(0.5)
    width = Inches(9)
    height = Inches(0.8)

    title_box = slide.shapes.add_textbox(left, top, width, height)
    title_frame = title_box.text_frame
    title_frame.text = title

    title_para = title_frame.paragraphs[0]
    title_para.font.size = Pt(32)
    title_para.font.bold = True

    # Add table
    rows = len(table_data)
    cols = len(table_data[0])

    table_top = Inches(1.5)
    table_left = Inches(0.5)
    table_width = Inches(9)
    table_height = Inches(4)

    # Calculate row heights
    row_heights = [Inches(0.5)] * rows

    shape = slide.shapes.add_table(rows, cols, table_left, table_top, table_width, table_height)
    table = shape.table

    # Fill table
    for i, row_data in enumerate(table_data):
        for j, cell_data in enumerate(row_data):
            cell = table.rows[i].cells[j]
            cell.text = str(cell_data).strip()

            # Format header row
            if i == 0:
                cell.text_frame.paragraphs[0].font.bold = True
                cell.text_frame.paragraphs[0].font.size = Pt(16)
                cell.fill.solid()
                cell.fill.fore_color.rgb = RGBColor(217, 217, 217)
            else:
                cell.text_frame.paragraphs[0].font.size = Pt(14)

    return slide


def add_image_slide(prs, title, image_path):
    """Add a slide with a large image."""
    slide = prs.slides.add_slide(prs.slide_layouts[5])

    # Add title
    left = Inches(0.5)
    top = Inches(0.5)
    width = Inches(9)
    height = Inches(0.8)

    title_box = slide.shapes.add_textbox(left, top, width, height)
    title_frame = title_box.text_frame
    title_frame.text = title

    title_para = title_frame.paragraphs[0]
    title_para.font.size = Pt(32)
    title_para.font.bold = True

    # Add image (large, centered)
    if Path(image_path).exists():
        img_left = Inches(1)
        img_top = Inches(1.5)
        img_width = Inches(8)

        try:
            slide.shapes.add_picture(str(image_path), img_left, img_top, width=img_width)
        except Exception as e:
            # Add text if image fails
            text_box = slide.shapes.add_textbox(Inches(1), Inches(2), Inches(8), Inches(1))
            text_box.text_frame.text = f"[Image: {image_path}]"
            text_box.text_frame.paragraphs[0].font.size = Pt(14)
            text_box.text_frame.paragraphs[0].font.color.rgb = RGBColor(255, 0, 0)

    return slide


def parse_markdown_to_slides(md_file, base_path=None):
    """Parse markdown file and extract slide content."""
    if base_path is None:
        base_path = Path(md_file).parent

    with open(md_file, 'r', encoding='utf-8') as f:
        content = f.read()

    # Split by horizontal rules (---) to identify slides
    sections = re.split(r'\n---+\n', content)

    slides = []
    current_section = {'title': '', 'content': [], 'images': [], 'tables': []}

    for section in sections:
        lines = section.strip().split('\n')
        if not lines or all(not line.strip() for line in lines):
            continue

        section_data = {'title': '', 'content': [], 'images': [], 'tables': []}

        # Extract title (first ## header or # header)
        title_found = False
        for i, line in enumerate(lines):
            line = line.strip()
            if line.startswith('## '):
                section_data['title'] = line[3:].strip()
                # Rest is content
                section_data['content'] = lines[i+1:]
                title_found = True
                break
            elif line.startswith('# '):
                section_data['title'] = line[2:].strip()
                section_data['content'] = lines[i+1:]
                title_found = True
                break

        if not title_found and lines:
            # No header found, use first line as title
            section_data['title'] = lines[0].strip()
            section_data['content'] = lines[1:]

        # Parse content for images and tables
        content_lines = []
        in_table = False
        table_data = []

        for line in section_data['content']:
            # Check for image
            img_match = re.match(r'!\[([^\]]*)\]\(([^)]+)\)', line)
            if img_match:
                img_path = base_path / img_match.group(2)
                section_data['images'].append(str(img_path))
                continue

            # Check for table start
            if '|' in line and line.strip().startswith('|'):
                if not in_table:
                    in_table = True
                    table_data = []
                # Parse table row
                cells = [cell.strip() for cell in line.split('|')[1:-1]]
                if cells and not all(c.startswith('---') for c in cells):
                    table_data.append(cells)
            elif in_table:
                # Table ended
                section_data['tables'].append(table_data)
                in_table = False
                content_lines.append(line)
            else:
                # Regular content
                line_stripped = line.strip()
                if line_stripped and not line_stripped.startswith('>'):
                    content_lines.append(line_stripped)

        if in_table:
            section_data['tables'].append(table_data)

        # Filter out empty lines and separators
        section_data['content'] = [l for l in content_lines
                                   if l and not l.startswith('---')]

        # Only add if has title or content
        if section_data['title'] or section_data['content'] or section_data['images']:
            slides.append(section_data)

    return slides


def markdown_to_ppt(md_file, output_file, base_path=None):
    """Convert markdown file to PowerPoint presentation."""
    if base_path is None:
        base_path = Path(md_file).parent

    # Create presentation
    prs = Presentation()
    prs.slide_width = Inches(10)
    prs.slide_height = Inches(7.5)

    # Parse markdown
    slides = parse_markdown_to_slides(md_file, base_path)

    # Convert each section to slides
    for slide_data in slides:
        title = slide_data['title']
        content = slide_data['content']
        images = slide_data['images']
        tables = slide_data['tables']

        # If first slide is title slide
        if len(prs.slides) == 0 and ('汇报' in title or 'Report' in title):
            subtitle = '\n'.join(content[:5]) if content else ''
            add_title_slide(prs, title, subtitle)
            continue

        # Handle images
        if images and len(images) == 1 and not content and not tables:
            # Single image slide
            add_image_slide(prs, title, images[0])
        elif images:
            # Content + image slide
            add_content_slide(prs, title, content, images[0])
            # Additional images on separate slides
            for img in images[1:]:
                add_image_slide(prs, title, img)
        elif tables:
            # Table slides
            for table in tables:
                if table:
                    add_table_slide(prs, title, table)
        elif content:
            # Content slide
            add_content_slide(prs, title, content)

    # Save presentation
    prs.save(output_file)
    print(f"PowerPoint saved to: {output_file}")
    print(f"Total slides: {len(prs.slides)}")


if __name__ == '__main__':
    import sys

    if len(sys.argv) < 2:
        print("Usage: python md_to_ppt.py <markdown_file> [output_file]")
        sys.exit(1)

    md_file = sys.argv[1]

    if len(sys.argv) >= 3:
        output_file = sys.argv[2]
    else:
        # Default output filename
        output_file = Path(md_file).stem + '.pptx'

    markdown_to_ppt(md_file, output_file)
