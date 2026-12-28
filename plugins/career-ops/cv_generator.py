"""ATS-Optimized CV & Resume Generator for Career-Ops Python Plugin."""

from __future__ import annotations

import os
import re
import subprocess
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
  @page {
    size: A4;
    margin: 12mm 15mm;
  }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    color: #1a1a1a;
    line-height: 1.4;
    font-size: 10pt;
    margin: 0;
    padding: 0;
  }
  .header {
    text-align: center;
    border-bottom: 2px solid #2563eb;
    padding-bottom: 8px;
    margin-bottom: 12px;
  }
  .name {
    font-size: 20pt;
    font-weight: 700;
    color: #0f172a;
    margin: 0 0 4px 0;
    letter-spacing: -0.5px;
  }
  .headline {
    font-size: 11pt;
    font-weight: 600;
    color: #2563eb;
    margin: 0 0 6px 0;
  }
  .contact-bar {
    font-size: 9pt;
    color: #475569;
    display: flex;
    justify-content: center;
    gap: 12px;
    flex-wrap: wrap;
  }
  .contact-bar a {
    color: #2563eb;
    text-decoration: none;
  }
  h2 {
    font-size: 11pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    color: #0f172a;
    border-bottom: 1px solid #cbd5e1;
    padding-bottom: 2px;
    margin: 12px 0 6px 0;
  }
  .section-content {
    margin-bottom: 8px;
  }
  .item {
    margin-bottom: 8px;
  }
  .item-header {
    display: flex;
    justify-content: space-between;
    font-weight: 600;
    font-size: 10pt;
    color: #1e293b;
  }
  .item-sub {
    display: flex;
    justify-content: space-between;
    font-style: italic;
    font-size: 9pt;
    color: #64748b;
    margin-bottom: 3px;
  }
  ul {
    margin: 3px 0 0 16px;
    padding: 0;
  }
  li {
    margin-bottom: 2.5px;
    font-size: 9.5pt;
  }
  .skill-group {
    margin-bottom: 4px;
    font-size: 9.5pt;
  }
  .skill-title {
    font-weight: 600;
    color: #1e293b;
  }
  .highlight {
    background-color: #fef08a;
    font-weight: 600;
  }
</style>
</head>
<body>

<div class="header">
  <div class="name">{{NAME}}</div>
  <div class="headline">{{HEADLINE}}</div>
  <div class="contact-bar">
    <span>📧 {{EMAIL}}</span>
    <span>📞 {{PHONE}}</span>
    <span>📍 {{LOCATION}}</span>
    <span>🔗 <a href="https://{{LINKEDIN}}">{{LINKEDIN}}</a></span>
    <span>💻 <a href="https://{{GITHUB}}">{{GITHUB}}</a></span>
  </div>
</div>

<div class="section-content">
  <h2>Professional Summary</h2>
  <p style="margin: 4px 0;">{{SUMMARY}}</p>
</div>

<div class="section-content">
  <h2>Technical Skills</h2>
  {{SKILLS_SECTION}}
</div>

<div class="section-content">
  <h2>Featured Projects & Experience</h2>
  {{EXPERIENCE_SECTION}}
</div>

<div class="section-content">
  <h2>Education</h2>
  {{EDUCATION_SECTION}}
</div>

</body>
</html>
"""


def tailor_cv_markdown(
    candidate: CandidateProfile,
    target_role: Optional[str] = None,
    keywords_to_emphasize: Optional[List[str]] = None,
) -> str:
    """Generate tailored Markdown CV with substituted variables and prioritized highlights."""
    cv_lines = candidate.cv_markdown.splitlines() if candidate.cv_markdown else []
    
    if not cv_lines:
        # Generate default tailored CV if no master cv.md
        headline = f"{candidate.full_name} | {target_role or candidate.target_roles[0]}"
        md = [
            f"# {candidate.full_name}",
            f"**{candidate.email}** | **{candidate.phone}** | **{candidate.location}**",
            f"[LinkedIn]({candidate.linkedin}) | [GitHub]({candidate.github})\n",
            "## Summary",
            candidate.exit_story or f"Results-driven software engineer specializing in {', '.join(candidate.target_roles[:2])}.",
            "\n## Technical Skills",
        ]
        if candidate.superpowers:
            md.append("- **Core Competencies:** " + ", ".join(candidate.superpowers))
        
        md.append("\n## Featured Projects & Proof Points")
        for pp in candidate.proof_points:
            md.append(f"### {pp.name}")
            md.append(f"- {pp.hero_metric}")
            if pp.url:
                md.append(f"- URL: {pp.url}")

        return "\n".join(md)

    tailored_text = "\n".join(cv_lines)
    
    # Token substitutions
    tailored_text = tailored_text.replace("{{NAME}}", candidate.full_name)
    tailored_text = tailored_text.replace("{{EMAIL}}", candidate.email)
    tailored_text = tailored_text.replace("{{PHONE}}", candidate.phone)
    tailored_text = tailored_text.replace("{{LINKEDIN}}", candidate.linkedin)
    tailored_text = tailored_text.replace("{{GITHUB}}", candidate.github)
    tailored_text = tailored_text.replace("{{LOCATION}}", candidate.location)

    return tailored_text


def generate_cv_html(
    candidate: CandidateProfile,
    target_role: Optional[str] = None,
    keywords: Optional[List[str]] = None,
) -> str:
    """Generate clean, ATS-compliant HTML for PDF rendering."""
    role = target_role or (candidate.target_roles[0] if candidate.target_roles else "Software Engineer")
    headline = candidate.headline or f"{candidate.full_name} | {role}"
    summary = candidate.exit_story or f"Software Engineer with proven expertise building full-stack applications and scalable systems."

    # Build Skills Section
    skills_html = []
    if candidate.superpowers:
        skills_html.append(f'<div class="skill-group"><span class="skill-title">Core Superpowers:</span> {", ".join(candidate.superpowers)}</div>')
    
    skills_html.append(f'<div class="skill-group"><span class="skill-title">Target Archetypes:</span> {", ".join(candidate.target_roles[:4])}</div>')
    skills_section = "\n".join(skills_html)

    # Build Experience / Projects Section
    exp_html = []
    for pp in candidate.proof_points:
        exp_html.append(f"""
<div class="item">
  <div class="item-header">
    <span>{pp.name}</span>
    <span>Production / Open Source</span>
  </div>
  <div class="item-sub">
    <span>Key Project & Architecture</span>
    <span>{f'<a href="{pp.url}">Repository</a>' if pp.url else ''}</span>
  </div>
  <ul>
    <li>{pp.hero_metric}</li>
  </ul>
</div>
""")
    if not exp_html:
        exp_html.append("""
<div class="item">
  <div class="item-header">
    <span>Full-Stack Software Development</span>
    <span>2024 - Present</span>
  </div>
  <ul>
    <li>Architected and deployed responsive web applications with authentication, REST APIs, and database integration.</li>
    <li>Maintained code quality with automated unit testing, CI/CD pipelines, and git version control.</li>
  </ul>
</div>
""")
    experience_section = "\n".join(exp_html)

    education_section = f"""
<div class="item">
  <div class="item-header">
    <span>Computer Science & Engineering</span>
    <span>{candidate.country}</span>
  </div>
  <div class="item-sub">
    <span>Bachelor of Engineering</span>
    <span>Class of 2026</span>
  </div>
</div>
"""

    html = HTML_ATS_TEMPLATE
    html = html.replace("{{NAME}}", candidate.full_name)
    html = html.replace("{{HEADLINE}}", headline)
    html = html.replace("{{EMAIL}}", candidate.email)
    html = html.replace("{{PHONE}}", candidate.phone or "+91 90253 92626")
    html = html.replace("{{LOCATION}}", candidate.location)
    html = html.replace("{{LINKEDIN}}", candidate.linkedin or "linkedin.com")
    html = html.replace("{{GITHUB}}", candidate.github or "github.com")
    html = html.replace("{{SUMMARY}}", summary)
    html = html.replace("{{SKILLS_SECTION}}", skills_section)
    html = html.replace("{{EXPERIENCE_SECTION}}", experience_section)
    html = html.replace("{{EDUCATION_SECTION}}", education_section)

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

    cand_output_dir = root_dir / "profiles" / cand.id / "output"
    cand_output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Generate Markdown
    md_content = tailor_cv_markdown(cand, target_role, keywords)
    md_path = output_dir / f"{base_name}.md"
    md_path.write_text(md_content, encoding="utf-8")
    (cand_output_dir / f"{base_name}.md").write_text(md_content, encoding="utf-8")

    # 2. Generate HTML
    html_content = generate_cv_html(cand, target_role, keywords)
    html_path = output_dir / f"{base_name}.html"
    html_path.write_text(html_content, encoding="utf-8")
    (cand_output_dir / f"{base_name}.html").write_text(html_content, encoding="utf-8")

    # 3. Generate PDF via Node generate-pdf.mjs if available or fallback
    pdf_path = output_dir / f"{base_name}.pdf"
    pdf_generated = False
    error_msg = ""

    node_script = root_dir / "generate-pdf.mjs"
    if node_script.exists():
        try:
            res = subprocess.run(
                ["node", str(node_script)],
                cwd=str(root_dir),
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            if pdf_path.exists():
                pdf_generated = True
        except Exception as exc:
            error_msg = str(exc)

    return {
        "success": True,
        "candidate": cand.full_name,
        "profile_id": cand.id,
        "markdown_path": str(md_path),
        "html_path": str(html_path),
        "pdf_path": str(pdf_path) if pdf_path.exists() else str(html_path),
        "pdf_generated": pdf_path.exists(),
        "error": error_msg if not pdf_path.exists() and error_msg else None,
    }
