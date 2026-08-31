"""
Main orchestrator for the Algerian developer job market scraper.
Run stages individually or all at once.
"""
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))


def stage_discovery():
    print("=" * 60)
    print("STAGE 1: DISCOVERY")
    print("Generating queries and collecting URLs from search engines")
    print("=" * 60)
    from discovery import run_discovery
    results = run_discovery()
    print(f"\nCollected {len(results)} unique URLs")
    return results


def stage_extraction():
    print("=" * 60)
    print("STAGE 2: EXTRACTION")
    print("Scraping individual job pages and extracting structured data")
    print("=" * 60)
    from extraction import run_extraction
    jobs = run_extraction()
    print(f"\nExtracted {len(jobs)} jobs")
    return jobs


def stage_analysis():
    print("=" * 60)
    print("STAGE 3: ANALYSIS")
    print("Analyzing the job market dataset")
    print("=" * 60)
    from analysis import run_analysis
    df = run_analysis()
    return df


def main():
    os.makedirs("data", exist_ok=True)

    if len(sys.argv) > 1:
        stage = sys.argv[1]
        if stage == "discover":
            stage_discovery()
        elif stage == "extract":
            stage_extraction()
        elif stage == "analyze":
            stage_analysis()
        else:
            print(f"Unknown stage: {stage}")
            print("Usage: python main.py [discover|extract|analyze]")
    else:
        stage_discovery()
        stage_extraction()
        stage_analysis()


if __name__ == "__main__":
    main()
