"""ATS-Optimized CV & Resume Generator for Career-Ops Python Plugin."""

from __future__ import annotations

import os
import re
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .models import CandidateProfile
from .profile_manager import get_default_root, load_profile

HTML_ATS_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>{{NAME}} - Resume</title>
<style>
  @page { size: A4; margin: 12mm 15mm; }
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; color: #1a1a1a; line-height: 1.4; font-size: 10pt; margin: 0; padding: 0; }
  .header { text-align: center; border-bottom: 2px solid #2563eb; padding-bottom: 8px; margin-bottom: 12px; }
  .name { font-size: 24pt; font-weight: 700; margin: 0 0 4px 0; color: #000; letter-spacing: -0.5px; }
  .contact-info { font-size: 9pt; color: #4b5563; margin-bottom: 8px; }
  .contact-info span { margin: 0 6px; }
  .summary { font-size: 10pt; margin-bottom: 12px; text-align: justify; }
  .section-title { font-size: 12pt; font-weight: 600; color: #1e3a8a; text-transform: uppercase; border-bottom: 1px solid #e5e7eb; padding-bottom: 2px; margin: 12px 0 8px 0; }
  .item { margin-bottom: 10px; }
  .item-header { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 2px; }
  .item-title { font-weight: 600; font-size: 10.5pt; color: #000; }
  .item-subtitle { font-style: italic; color: #4b5563; font-size: 9.5pt; }
  .item-date { font-size: 9pt; color: #6b7280; font-weight: 500; }
  ul { margin: 4px 0 0 0; padding-left: 18px; }
  li { margin-bottom: 3px; }
  .skills-container { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 4px; }
  .skill-group { margin-bottom: 6px; }
  .skill-title { font-weight: 600; color: #374151; display: inline-block; width: 120px; }
</style>
</head>
<body>
<div class="header">
  <h1 class="name">{{NAME}}</h1>
  <div class="contact-info">
    <span>{{EMAIL}}</span> | <span>{{PHONE}}</span> | <span>{{LOCATION}}</span><br>
    <span>{{LINKEDIN}}</span> | <span>{{GITHUB}}</span> | <span>{{PORTFOLIO}}</span>
  </div>
</div>
<div class="summary">{{SUMMARY}}</div>
<div class="section-title">Technical Skills</div>
<div class="skills-container">{{SKILLS}}</div>
<div class="section-title">Experience & Projects</div>
{{EXPERIENCE}}
<div class="section-title">Education</div>
{{EDUCATION}}
</body>
</html>
"""


def tailor_cv_markdown(
    candidate: CandidateProfile,
    target_role: Optional[str] = None,
    keywords: Optional[List[str]] = None,
) -> str:
    """Generate ATS-optimized markdown CV."""
    role = target_role or (candidate.target_roles[0] if candidate.target_roles else "Software Engineer")
    headline = candidate.headline or f"{candidate.full_name} | {role}"
    summary = candidate.exit_story or f"Software Engineer with proven expertise building full-stack applications."
    
    md = [
        f"# {candidate.full_name}",
        f"{candidate.email} | {candidate.phone} | {candidate.location}",
        f"LinkedIn: {candidate.linkedin} | GitHub: {candidate.github}",
        "---",
        f"**{headline}**",
        summary,
        "",
        "## Technical Skills",
        f"- **Core Superpowers:** {', '.join(candidate.superpowers) if candidate.superpowers else ''}",
        f"- **Target Archetypes:** {', '.join(candidate.target_roles)}",
        "",
        "## Experience & Projects"
    ]

    for pp in candidate.proof_points:
        md.append(f"### {pp.name}")
        md.append(f"*{', '.join(pp.technologies)}* | {''}")
        md.append(f"- **{pp.hero_metric}**")
        if pp.url:
            md.append(f"- [View Project]({pp.url})")
        md.append("")

    return "\n".join(md)


def generate_cv_html(
    candidate: CandidateProfile,
    target_role: Optional[str] = None,
    keywords: Optional[List[str]] = None,
) -> str:
    """Generate clean, ATS-compliant HTML for PDF rendering."""
    role = target_role or (candidate.target_roles[0] if candidate.target_roles else "Software Engineer")
    summary = candidate.exit_story or f"Software Engineer with proven expertise building full-stack applications and scalable systems."

    skills_html = []
    if candidate.superpowers:
        skills_html.append(f'<div class="skill-group"><span class="skill-title">Core Superpowers:</span> {", ".join(candidate.superpowers)}</div>')
    
    skills_html.append(f'<div class="skill-group"><span class="skill-title">Target Archetypes:</span> {", ".join(candidate.target_roles[:4])}</div>')
    skills_section = "\n".join(skills_html)

    exp_html = []
    for pp in candidate.proof_points:
        exp_html.append(f"""
        <div class="item">
          <div class="item-header">
            <span class="item-title">{pp.name}</span>
            <span class="item-date">{''}</span>
          </div>
          <div class="item-subtitle">{', '.join(pp.technologies)}</div>
          <ul>
            <li><strong>{pp.hero_metric}</strong></li>
            {f"<li><a href='{pp.url}'>View Project</a></li>" if pp.url else ""}
          </ul>
        </div>
        """)
    
    html = HTML_ATS_TEMPLATE
    html = html.replace("{{NAME}}", candidate.full_name)
    html = html.replace("{{EMAIL}}", candidate.email)
    html = html.replace("{{PHONE}}", candidate.phone)
    html = html.replace("{{LOCATION}}", candidate.location)
    html = html.replace("{{LINKEDIN}}", candidate.linkedin or "")
    html = html.replace("{{GITHUB}}", candidate.github or "")
    html = html.replace("{{PORTFOLIO}}", candidate.portfolio_url or "")
    html = html.replace("{{SUMMARY}}", summary)
    html = html.replace("{{SKILLS}}", skills_section)
    html = html.replace("{{EXPERIENCE}}", "\n".join(exp_html))
    
    edu_html = '<div class="item"><div class="item-header"><span class="item-title">B.E. Computer Science and Engineering</span><span class="item-date">2022 - 2026</span></div><div class="item-subtitle">K.S.R. College of Engineering, Tiruchengode | CGPA: 7.9</div></div>'
    html = html.replace("{{EDUCATION}}", edu_html)

    return html


def generate_cv(
    profile_id: Optional[str] = None,
    target_role: Optional[str] = None,
    company: Optional[str] = None,
    keywords: Optional[List[str]] = None,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Generate ATS CV HTML and PDF files for a candidate."""
    root_dir = root or get_default_root()
    cand = load_profile(profile_id, root_dir)

    company_slug = re.sub(r'[^a-zA-Z0-9]', '-', (company or "general").lower())
    timestamp = datetime.now().strftime("%Y%m%d")
    base_name = f"cv-{cand.id}-{company_slug}-{timestamp}"

    output_dir = root_dir / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Generate Markdown
    md_content = tailor_cv_markdown(cand, target_role, keywords)
    md_path = output_dir / f"{base_name}.md"
    md_path.write_text(md_content, encoding="utf-8")

    # 2. Generate HTML
    html_content = generate_cv_html(cand, target_role, keywords)
    html_path = output_dir / f"{base_name}.html"
    html_path.write_text(html_content, encoding="utf-8")

    # 3. Generate PDF via Playwright (if available)
    pdf_path = output_dir / f"{base_name}.pdf"
    pdf_generated = False
    error_msg = ""

    try:
        from playwright.sync_api import sync_playwright
        
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.set_content(html_content)
            page.pdf(path=str(pdf_path), format="A4", print_background=True)
            browser.close()
            
        if pdf_path.exists():
            pdf_generated = True
    except ImportError:
        error_msg = "Playwright library is not installed. Run: pip install playwright && playwright install"
    except Exception as exc:
        error_msg = str(exc)

    return {
        "success": True,
        "candidate": cand.full_name,
        "profile_id": cand.id,
        "markdown_path": str(md_path),
        "html_path": str(html_path),
        "pdf_path": str(pdf_path) if pdf_path.exists() else str(html_path),
        "pdf_generated": pdf_generated,
        "error": error_msg if not pdf_generated and error_msg else None,
    }
