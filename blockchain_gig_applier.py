#!/usr/bin/env python3
"""
Fiverr MCP + JobSpy Integration Script - Apply Assistant
Scans for blockchain-related gigs and generates application templates
"""

import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from jobspy import Site, scrape_jobs
from fiverr_mcp_server.tools import search_gigs, get_gig_details

# CV Path
CV_PATH = Path("/Volumes/External/bensonmac/Documents/BensonProject/career-ops/cv.md")

def extract_skills_from_cv(cv_path: Path) -> dict[str, list[str]]:
    """Extract skills and experience from CV markdown file."""
    with open(cv_path, "r", encoding="utf-8") as f:
        content = f.read()
    
    skills = {
        "blockchain": [],
        "languages": [],
        "frameworks": [],
        "databases": [],
        "infrastructure": [],
    }
    
    # Blockchain skills
    blockchain_match = re.search(r"## Skills\n(.*?)(?=##|$)", content, re.DOTALL)
    if blockchain_match:
        blockchain_text = blockchain_match.group(1)
        if "Ethereum" in blockchain_text:
            skills["blockchain"].append("Ethereum")
        if "Tron" in blockchain_text:
            skills["blockchain"].append("Tron")
        if "Hyperledger" in blockchain_text:
            skills["blockchain"].append("Hyperledger")
        if "Solidity" in blockchain_text:
            skills["blockchain"].append("Solidity")
        if "Web3" in blockchain_text or "Web3.js" in blockchain_text:
            skills["blockchain"].append("Web3.js")
        if "DeFi" in blockchain_text:
            skills["blockchain"].append("DeFi")
        if "NFT" in blockchain_text:
            skills["blockchain"].append("NFT")
        if "ERC" in blockchain_text:
            skills["blockchain"].append("Smart Contracts")
        if "IPFS" in blockchain_text:
            skills["blockchain"].append("IPFS")
    
    # Languages
    if "Solidity" in content:
        skills["languages"].append("Solidity")
    if "JavaScript" in content or "TypeScript" in content:
        skills["languages"].extend(["JavaScript", "TypeScript"])
    if "Python" in content:
        skills["languages"].append("Python")
    if "Node.js" in content:
        skills["frameworks"].append("Node.js")
    if "NestJS" in content:
        skills["frameworks"].append("NestJS")
    if "React" in content:
        skills["frameworks"].extend(["React", "React Native", "Next.js"])
    
    # Databases
    if "PostgreSQL" in content:
        skills["databases"].append("PostgreSQL")
    if "MongoDB" in content:
        skills["databases"].append("MongoDB")
    
    # Infrastructure
    if "AWS" in content:
        skills["infrastructure"].append("AWS")
    if "Docker" in content:
        skills["infrastructure"].append("Docker")
    if "Kubernetes" in content:
        skills["infrastructure"].append("Kubernetes")
    
    return skills

def search_fiverr_blockchain_gigs(skills: dict[str, list[str]]) -> list[dict[str, Any]]:
    """Search Fiverr for blockchain-related gigs."""
    gigs = []
    search_terms = [
        "blockchain developer",
        "solidity developer",
        "ethereum smart contract",
        "defi development",
        "nft marketplace",
        "cryptocurrency exchange",
        "web3 developer"
    ]
    
    for term in search_terms:
        try:
            result = search_gigs(
                query=term,
                category="programming-tech",
                sort_by="best_selling",
                page=1
            )
            if hasattr(result, "gigs") and result.gigs:
                for gig in result.gigs[:5]:  # Top 5 per search term
                    gigs.append({
                        "title": getattr(gig, "title", "N/A"),
                        "seller": getattr(gig, "seller_name", "N/A"),
                        "url": getattr(gig, "url", "N/A"),
                        "rating": getattr(gig, "rating", None),
                        "reviews": getattr(gig, "reviews_count", None),
                        "type": "fiverr_gig",
                        "raw_gig": gig
                    })
        except Exception as e:
            print(f"Error searching for '{term}': {e}", file=sys.stderr)
    
    return gigs

def get_gig_matching_score(gig_title: str, skills: dict[str, list[str]]) -> int:
    """Calculate how well a gig matches user's CV skills."""
    title_lower = gig_title.lower()
    score = 0
    
    for category, skill_list in skills.items():
        for skill in skill_list:
            if skill.lower() in title_lower:
                score += 10
    
    return score

def generate_outreach_template(gig: dict[str, Any], user_cv_summary: str) -> str:
    """Generate a custom outreach message for a Fiverr gig."""
    template = f"""Hi {gig['seller'].split('_')[0].title()},

I'm Benson, a Blockchain Lead with 13+ years of experience including 9+ years in blockchain/DApp development.

I've reviewed your gig **"{gig['title']}"** and I'm very interested in collaborate on this project.

My relevant experience includes:
- 17+ blockchain projects delivered (exchanges, DeFi, NFT marketplaces)
- Custom EVM-compatible chain development
- Solidity smart contracts for Ethereum, Tron, and other chains
- DeFi protocols, multichain NFT markets, RWA tokenization

I'm currently available and would love to discuss how I can help deliver this project successfully.

Best regards,
Benson K B
Blockchain Lead | Certified AI & Generative AI
📱 +91 91599 33030
✉️ bensonkb@live.in
🔗 linkedin.com/in/benson-k-b-91a88722a
"""
    return template

def main():
    print("=" * 70)
    print("BLOCKCHAIN JOB & GIG SCANNER - APPLY ASSISTANT")
    print(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    # Extract skills from CV
    print("\n[1/5] Extracting skills from CV...")
    skills = extract_skills_from_cv(CV_PATH)
    print(f"   Found {len(skills['blockchain'])} blockchain skills")
    print(f"   Blockchain: {', '.join(skills['blockchain'])}")
    
    # Search Fiverr gigs
    print("\n[2/5] Searching Fiverr for blockchain gigs...")
    all_gigs = search_fiverr_blockchain_gigs(skills)
    print(f"   Found {len(all_gigs)} gigs")
    
    # Filter and score gigs
    print("\n[3/5] Scoring gigs for relevance...")
    scored_gigs = []
    for gig in all_gigs:
        score = get_gig_matching_score(gig['title'], skills)
        if score >= 40:  # Minimum threshold
            scored_gigs.append({**gig, 'match_score': score})
    
    scored_gigs.sort(key=lambda x: x['match_score'], reverse=True)
    print(f"   Found {len(scored_gigs)} relevant gigs (score >= 40)")
    
    # Output top gigs
    print("\n" + "=" * 70)
    print("TOP MATCHED GIGS (Ready for Application)")
    print("=" * 70)
    
    output_templates = []
    
    for i, gig in enumerate(scored_gigs[:10], 1):
        print(f"\n{'='*70}")
        print(f"#{i} | Match Score: {gig['match_score']}/100")
        print(f"{'='*70}")
        print(f"   Title: {gig['title']}")
        print(f"   Seller: {gig['seller']}")
        print(f"   Rating: {gig['rating']} ({gig['reviews']} reviews)")
        print(f"   URL: {gig['url']}")
        
        # Generate outreach template
        template = generate_outreach_template(gig, "Blockchain Lead with 13+ years experience")
        output_templates.append({
            'gig': gig,
            'template': template
        })
        
        print(f"\n   [OUTREACH TEMPLATE]")
        print(f"   ----------------------------------------")
        print(template)
    
    # Save to file
    output_path = Path("/Volumes/External/bensonmac/Documents/BensonProject/career-ops/output/blockchain_gigs_apply.md")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write("# Blockchain Gig Application Templates\n\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write(f"Total gigs scanned: {len(all_gigs)}\n")
        f.write(f"Relevant gigs found: {len(scored_gigs)}\n\n")
        
        for i, item in enumerate(output_templates, 1):
            gig = item['gig']
            template = item['template']
            f.write(f"## #{i} | {gig['title']}\n\n")
            f.write(f"**Seller:** {gig['seller']} | **Rating:** {gig['rating']} ({gig['reviews']} reviews)\n\n")
            f.write(f"**URL:** {gig['url']}\n\n")
            f.write(f"**Match Score:** {gig['match_score']}/100\n\n")
            f.write(f"### Outreach Message\n\n")
            f.write(f"```\n{template}```\n\n")
    
    print("\n" + "=" * 70)
    print(f"[✓] Saved {len(output_templates)} application templates to:")
    print(f"    {output_path}")
    print("=" * 70)
    
    print("\nNext Steps:")
    print("1. Review each gig on Fiverr (click the URL)")
    print("2. Copy the outreach template for the gig you want to apply to")
    print("3. Send via Fiverr messages to the seller")
    print("\nDone!")

if __name__ == "__main__":
    main()
