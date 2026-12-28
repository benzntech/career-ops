#!/usr/bin/env python3
"""
Fiverr MCP + JobSpy Integration Script
Scans for blockchain-related opportunities matching user CV profile
"""

import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from jobspy import Site, scrape_jobs
from fiverr_mcp_server.tools import search_gigs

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

def match_jobs_to_cv(jobs_df: pd.DataFrame, skills: dict[str, list[str]]) -> list[dict[str, Any]]:
    """Score and filter jobs based on CV skills."""
    matched_jobs = []
    
    required_terms = [
        "blockchain", "web3", "solidity", "ethereum", "defi", 
        "nft", "smart contract", "dapp", "cryptocurrency", "exchange"
    ]
    
    for _, row in jobs_df.iterrows():
        description = str(row.get("description", "")).lower()
        title = str(row.get("title", "")).lower()
        
        # Check for blockchain-related keywords
        has_blockchain_keyword = any(term in description or term in title 
                                     for term in required_terms)
        
        if not has_blockchain_keyword:
            continue
        
        # Score based on skill matches
        score = 0
        matches = []
        
        for category, skill_list in skills.items():
            for skill in skill_list:
                if skill.lower() in description or skill.lower() in title:
                    score += 10
                    matches.append(skill)
        
        # Bonus for senior-level experience
        if any(term in title for term in ["senior", "lead", "principal", "architect"]):
            score += 20
        
        if score >= 30:  # Minimum threshold
            matched_jobs.append({
                "title": row.get("title", "N/A"),
                "company": row.get("company", "N/A"),
                "location": row.get("location", "N/A"),
                "remote": row.get("is_remote", False),
                "url": row.get("company_url", row.get("job_url", "N/A")),
                "score": score,
                "matches": list(set(matches)),
            })
    
    # Sort by score descending
    matched_jobs.sort(key=lambda x: x["score"], reverse=True)
    return matched_jobs

def search_fiverr_blockchain_gigs(skills: dict[str, list[str]]) -> list[dict[str, Any]]:
    """Search Fiverr for blockchain-related gigs (for freelance opportunities)."""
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
                for gig in result.gigs[:3]:  # Top 3 per search term
                    gigs.append({
                        "title": getattr(gig, "title", "N/A"),
                        "seller": getattr(gig, "seller_name", "N/A"),
                        "url": getattr(gig, "url", "N/A"),
                        "rating": getattr(gig, "rating", None),
                        "reviews": getattr(gig, "reviews_count", None),
                        "type": "fiverr_gig"
                    })
        except Exception as e:
            print(f"Error searching for '{term}': {e}", file=sys.stderr)
    
    return gigs

def main():
    print("=" * 60)
    print("BLOCKCHAIN JOB & GIG SCANNER")
    print(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    # Extract skills from CV
    print("\n[1/4] Extracting skills from CV...")
    skills = extract_skills_from_cv(CV_PATH)
    print(f"   Found {len(skills['blockchain'])} blockchain skills")
    print(f"   Blockchain: {', '.join(skills['blockchain'])}")
    print(f"   Languages: {', '.join(skills['languages'])}")
    print(f"   Frameworks: {', '.join(skills['frameworks'])}")
    
    # Search job boards
    print("\n[2/4] Searching job boards...")
    job_results = scrape_jobs(
        site_name=[Site.LINKEDIN, Site.INDEED, Site.GLASSDOOR],
        search_term="blockchain developer",
        location="India",
        is_remote=True,
        job_type="fulltime",
        results_wanted=25,
        verbose=1,
        linkedin_fetch_description=True
    )
    
    print(f"   Found {len(job_results)} total jobs")
    
    # Match jobs to CV
    print("\n[3/4] Matching jobs to CV profile...")
    matched_jobs = match_jobs_to_cv(job_results, skills)
    print(f"   Matched {len(matched_jobs)} jobs")
    
    # Search Fiverr gigs
    print("\n[4/4] Searching freelance gigs on Fiverr...")
    fiverr_gigs = search_fiverr_blockchain_gigs(skills)
    print(f"   Found {len(fiverr_gigs)} gigs")
    
    # Output results
    print("\n" + "=" * 60)
    print("TOP MATCHED JOBS")
    print("=" * 60)
    
    for i, job in enumerate(matched_jobs[:10], 1):
        print(f"\n#{i} | Score: {job['score']}")
        print(f"   Title: {job['title']}")
        print(f"   Company: {job['company']}")
        print(f"   Location: {job['location']} | Remote: {job['remote']}")
        print(f"   Matches: {', '.join(job['matches'])}")
        print(f"   URL: {job['url']}")
    
    print("\n" + "=" * 60)
    print("TOP FREELANCE GIGS (FIVERR)")
    print("=" * 60)
    
    for i, gig in enumerate(fiverr_gigs[:10], 1):
        print(f"\n#{i}")
        print(f"   Title: {gig['title']}")
        print(f"   Seller: {gig['seller']}")
        print(f"   Rating: {gig['rating']} ({gig['reviews']} reviews)")
        print(f"   URL: {gig['url']}")
    
    # Save results to CSV
    output_path = Path("/Volumes/External/bensonmac/Documents/BensonProject/career-ops/output/blockchain_jobs_scan.csv")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    if matched_jobs:
        jobs_df = pd.DataFrame(matched_jobs)
        jobs_df.to_csv(output_path, index=False)
        print(f"\n[✓] Saved matched jobs to: {output_path}")
    
    print("\nDone!")

if __name__ == "__main__":
    main()
