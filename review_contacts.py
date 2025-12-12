#!/usr/bin/env python3
# /// script
# dependencies = [
#   "pandas",
#   "rich",
#   "readchar",
# ]
# ///

"""
Contact Review CLI Tool
Reviews EAGx Amsterdam attendees and tracks interest in connecting with them.
"""

import os
import sys
import signal
from pathlib import Path
import pandas as pd
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich import print as rprint
import readchar


# File paths
SCRIPT_DIR = Path(__file__).parent
EAGX_AMSTERDAM_CSV = SCRIPT_DIR / "eagx_amsterdam.csv"
SWAPCARD_CONTACTS_CSV = SCRIPT_DIR / "swapcard_contacts.csv"
CONTACT_REVIEWS_CSV = SCRIPT_DIR / "contact_reviews.csv"

# Rich console
console = Console()


def normalize_name(first_name, last_name):
    """Normalize name for matching (lowercase, strip whitespace)."""
    if pd.isna(first_name):
        first_name = ""
    if pd.isna(last_name):
        last_name = ""
    return f"{str(first_name).strip().lower()} {str(last_name).strip().lower()}".strip()


def normalize_linkedin(url):
    """Normalize LinkedIn URL for matching."""
    if pd.isna(url) or not url:
        return None
    url = str(url).strip()
    # Handle different LinkedIn URL formats
    if "linkedin.com" in url.lower():
        # Extract the username part
        if "/in/" in url:
            username = url.split("/in/")[-1].rstrip("/")
            return username.lower()
    return url.lower()


def load_swapcard_contacts():
    """Load historical contacts and build lookup dictionaries."""
    console.print("[cyan]Loading historical contacts...[/cyan]")

    if not SWAPCARD_CONTACTS_CSV.exists():
        console.print(f"[yellow]Warning: {SWAPCARD_CONTACTS_CSV} not found. Continuing without contact history.[/yellow]")
        return {}, {}

    df = pd.read_csv(SWAPCARD_CONTACTS_CSV)

    name_lookup = {}
    linkedin_lookup = {}

    for _, row in df.iterrows():
        # Build name lookup
        norm_name = normalize_name(row.get("First name", ""), row.get("Last name", ""))
        if norm_name:
            first_event = row.get("Event of first connection ", "Unknown")
            other_events = row.get("Other events in common", "")

            # Combine events
            events = []
            if pd.notna(first_event) and first_event:
                events.append(first_event)
            if pd.notna(other_events) and other_events:
                # Split by semicolon or comma
                other_event_list = [e.strip() for e in str(other_events).replace(";", ",").split(",") if e.strip()]
                events.extend(other_event_list)

            name_lookup[norm_name] = {
                "first_event": first_event if pd.notna(first_event) else "Unknown",
                "all_events": events
            }

        # Build LinkedIn lookup
        linkedin_url = row.get("Linkedin", "")
        norm_linkedin = normalize_linkedin(linkedin_url)
        if norm_linkedin:
            first_event = row.get("Event of first connection ", "Unknown")
            other_events = row.get("Other events in common", "")

            events = []
            if pd.notna(first_event) and first_event:
                events.append(first_event)
            if pd.notna(other_events) and other_events:
                other_event_list = [e.strip() for e in str(other_events).replace(";", ",").split(",") if e.strip()]
                events.extend(other_event_list)

            linkedin_lookup[norm_linkedin] = {
                "first_event": first_event if pd.notna(first_event) else "Unknown",
                "all_events": events
            }

    console.print(f"[green]✓ Loaded {len(name_lookup)} contacts by name, {len(linkedin_lookup)} by LinkedIn[/green]")
    return name_lookup, linkedin_lookup


def load_eagx_attendees():
    """Load EAGx Amsterdam attendees."""
    console.print("[cyan]Loading EAGx Amsterdam attendees...[/cyan]")

    if not EAGX_AMSTERDAM_CSV.exists():
        console.print(f"[red]Error: {EAGX_AMSTERDAM_CSV} not found![/red]")
        sys.exit(1)

    # Skip the first 5 CSV rows (header description rows)
    # Row 5 (0-indexed) contains: "First Name,Last Name,Company,..."
    df = pd.read_csv(EAGX_AMSTERDAM_CSV, skiprows=range(5))

    console.print(f"[green]✓ Loaded {len(df)} attendees[/green]")
    return df


def load_reviewed_contacts():
    """Load already-reviewed contacts."""
    if not CONTACT_REVIEWS_CSV.exists():
        return set()

    df = pd.read_csv(CONTACT_REVIEWS_CSV)
    reviewed = set(df["Name"].tolist())
    console.print(f"[green]✓ Found {len(reviewed)} already-reviewed contacts[/green]")
    return reviewed


def find_contact_match(first_name, last_name, linkedin_url, name_lookup, linkedin_lookup):
    """
    Find if person is an existing contact.
    Returns: dict with match info or None
    """
    # Try name match first
    norm_name = normalize_name(first_name, last_name)
    if norm_name in name_lookup:
        return {
            "matched_by": "name",
            **name_lookup[norm_name]
        }

    # Try LinkedIn match as fallback
    norm_linkedin = normalize_linkedin(linkedin_url)
    if norm_linkedin and norm_linkedin in linkedin_lookup:
        return {
            "matched_by": "linkedin",
            **linkedin_lookup[norm_linkedin]
        }

    return None


def clear_screen():
    """Clear the terminal screen."""
    console.clear()


def display_contact(row, contact_match, index, total):
    """Display contact information in a formatted way."""
    clear_screen()

    # Header
    console.print(f"\n[bold cyan]Contact {index + 1}/{total}[/bold cyan]\n")

    # Name
    first_name = row.get("First Name", "")
    last_name = row.get("Last Name", "")
    full_name = f"{first_name} {last_name}".strip()
    console.print(f"[bold yellow]Name:[/bold yellow] {full_name}")

    # Job and Company
    job_title = row.get("Job Title", "")
    company = row.get("Company", "")
    if pd.notna(job_title) and job_title:
        console.print(f"[bold yellow]Job Title:[/bold yellow] {job_title}")
    if pd.notna(company) and company:
        console.print(f"[bold yellow]Company:[/bold yellow] {company}")

    # LinkedIn
    linkedin = row.get("LinkedIn", "")
    if pd.notna(linkedin) and linkedin:
        console.print(f"[bold yellow]LinkedIn:[/bold yellow] [link={linkedin}]{linkedin}[/link]")

    console.print()

    # Existing contact indicator
    if contact_match:
        console.print(Panel(
            f"[bold green]✓ EXISTING CONTACT[/bold green]\n"
            f"First met: {contact_match['first_event']}\n"
            f"Events: {', '.join(contact_match['all_events']) if contact_match['all_events'] else 'N/A'}\n"
            f"(Matched by: {contact_match['matched_by']})",
            border_style="green"
        ))
        console.print()

    # Biography
    bio = row.get("Biography", "")
    if pd.notna(bio) and bio:
        console.print(Panel(
            bio,
            title="[bold]Biography[/bold]",
            border_style="blue"
        ))
        console.print()

    # How they can help
    how_help = row.get("How I Can Help Others", "")
    if pd.notna(how_help) and how_help:
        console.print(Panel(
            how_help,
            title="[bold]How they can help[/bold]",
            border_style="magenta"
        ))
        console.print()

    # How others can help them
    how_others_help = row.get("How Others Can Help Me", "")
    if pd.notna(how_others_help) and how_others_help:
        console.print(Panel(
            how_others_help,
            title="[bold]How others can help them[/bold]",
            border_style="cyan"
        ))
        console.print()

    # Swapcard
    swapcard = row.get("Swapcard", "")
    if pd.notna(swapcard) and swapcard:
        console.print(f"[dim]Swapcard: {swapcard}[/dim]")
        console.print()


def save_decision(name, swapcard_link, decision, scheduled, note=""):
    """Save a decision to the CSV file."""
    # Create file with header if it doesn't exist
    if not CONTACT_REVIEWS_CSV.exists():
        with open(CONTACT_REVIEWS_CSV, 'w') as f:
            f.write("Name,Swapcard Link,Decision,Scheduled,Note\n")
            f.flush()
            os.fsync(f.fileno())

    # Append the decision
    with open(CONTACT_REVIEWS_CSV, 'a') as f:
        # Escape quotes in fields if needed
        name_escaped = name.replace('"', '""')
        swapcard_escaped = swapcard_link.replace('"', '""') if swapcard_link else ""
        note_escaped = note.replace('"', '""') if note else ""
        scheduled_val = "TRUE" if scheduled else ""
        f.write(f'"{name_escaped}","{swapcard_escaped}",{decision},{scheduled_val},"{note_escaped}"\n')
        f.flush()
        os.fsync(f.fileno())  # Force write to disk


def sort_output_csv():
    """Sort the output CSV by Scheduled (TRUE first) then Decision."""
    if not CONTACT_REVIEWS_CSV.exists():
        return

    df = pd.read_csv(CONTACT_REVIEWS_CSV)

    # Create a sort key: Scheduled=TRUE gets 0, empty gets 1
    df['_scheduled_sort'] = df['Scheduled'].apply(lambda x: 0 if str(x).upper() == 'TRUE' else 1)

    # Create a sort key for decision: yes=0, maybe=1, message=2, no=3
    decision_order = {'yes': 0, 'maybe': 1, 'message': 2, 'no': 3}
    df['_decision_sort'] = df['Decision'].map(decision_order)

    # Sort by scheduled first, then decision
    df = df.sort_values(['_scheduled_sort', '_decision_sort'])

    # Drop the sort columns
    df = df.drop(columns=['_scheduled_sort', '_decision_sort'])

    # Save back
    df.to_csv(CONTACT_REVIEWS_CSV, index=False)
    console.print(f"\n[green]✓ Saved and sorted results to {CONTACT_REVIEWS_CSV}[/green]")


def signal_handler(signum, frame):
    """Handle Ctrl+C gracefully."""
    console.print("\n\n[yellow]Interrupted! Sorting and saving...[/yellow]")
    sort_output_csv()
    console.print("[bold]Goodbye![/bold]")
    sys.exit(0)


def main():
    """Main CLI loop."""
    # Set up signal handler for Ctrl+C
    signal.signal(signal.SIGINT, signal_handler)

    console.print("\n")
    console.print(Panel(
        "[bold cyan]EAGx Amsterdam 2025 - Contact Review Tool[/bold cyan]",
        border_style="cyan"
    ))
    console.print()

    # Load data
    name_lookup, linkedin_lookup = load_swapcard_contacts()
    attendees_df = load_eagx_attendees()
    reviewed_set = load_reviewed_contacts()

    console.print()
    console.print(f"[bold green]Ready to review {len(attendees_df) - len(reviewed_set)} contacts[/bold green]")
    console.print()
    console.print("[dim]Press any key to start...[/dim]", end="")
    readchar.readkey()
    console.print()

    # Track stats
    stats = {"yes": 0, "maybe": 0, "no": 0, "scheduled": 0, "message": 0}

    # Review each contact
    for index, row in attendees_df.iterrows():
        first_name = row.get("First Name", "")
        last_name = row.get("Last Name", "")
        full_name = f"{first_name} {last_name}".strip()

        # Skip if already reviewed
        if full_name in reviewed_set:
            continue

        # Find if they're an existing contact
        linkedin_url = row.get("LinkedIn", "")
        contact_match = find_contact_match(first_name, last_name, linkedin_url, name_lookup, linkedin_lookup)

        # Display contact
        display_contact(row, contact_match, index, len(attendees_df))

        # Get decision with single keypress
        console.print("\n[bold cyan]Want to talk to them?[/bold cyan]")
        console.print("  [bold green]y[/bold green] - Yes, want to talk")
        console.print("  [bold yellow]u[/bold yellow] - Uncertain, potentially interested")
        console.print("  [bold red]n[/bold red] - No, not interested")
        console.print("  [bold magenta]p[/bold magenta] - Already planning to meet")
        console.print("  [bold cyan]m[/bold cyan] - Message (don't meet, but send a message)")
        console.print("  [bold blue]s[/bold blue] - Skip for now")
        console.print("  [bold dim]q[/bold dim] - Quit and save")
        console.print("\n[dim]Press a key...[/dim]", end="")

        while True:
            key = readchar.readkey().lower()
            if key in ['y', 'u', 'n', 'p', 'm', 's', 'q']:
                choice = key
                console.print(f" {key}")
                break

        if choice is None or choice == 'q':
            console.print("\n[yellow]Quitting... Sorting results...[/yellow]")
            sort_output_csv()
            console.print(f"\n[bold green]Reviewed {sum(stats.values())} contacts:[/bold green]")
            console.print(f"  [green]Yes:[/green] {stats['yes']}")
            console.print(f"  [yellow]Maybe:[/yellow] {stats['maybe']}")
            console.print(f"  [red]No:[/red] {stats['no']}")
            console.print(f"  [cyan]Already scheduled:[/cyan] {stats['scheduled']}")
            console.print(f"  [magenta]Message:[/magenta] {stats['message']}")
            console.print("\n[bold]Goodbye![/bold]")
            return
        elif choice == 's':
            # Skip - don't save decision, don't add to reviewed set
            continue

        # Handle decision and get note if applicable
        note = ""
        if choice == 'y':
            decision = "yes"
            scheduled = False
            stats["yes"] += 1
            # Ask for note
            console.print("\n[dim]Add a note (or press Enter to skip):[/dim]")
            note = input().strip()
        elif choice == 'u':
            decision = "maybe"
            scheduled = False
            stats["maybe"] += 1
        elif choice == 'n':
            decision = "no"
            scheduled = False
            stats["no"] += 1
        elif choice == 'p':
            decision = "yes"
            scheduled = True
            stats["scheduled"] += 1
            stats["yes"] += 1
        elif choice == 'm':
            decision = "message"
            scheduled = False
            stats["message"] = stats.get("message", 0) + 1
            # Ask for note/message
            console.print("\n[dim]Message to send (or press Enter to skip):[/dim]")
            note = input().strip()

        # Save decision
        swapcard_link = row.get("Swapcard", "")
        save_decision(full_name, swapcard_link, decision, scheduled, note)
        reviewed_set.add(full_name)
        console.print("[dim]✓ Saved[/dim]")

    # Finished all contacts
    console.print("\n")
    console.print(Panel(
        "[bold green]All contacts reviewed![/bold green]",
        border_style="green"
    ))
    sort_output_csv()
    console.print(f"\n[bold]Reviewed {sum(stats.values())} contacts:[/bold]")
    console.print(f"  [green]Yes:[/green] {stats['yes']}")
    console.print(f"  [yellow]Maybe:[/yellow] {stats['maybe']}")
    console.print(f"  [red]No:[/red] {stats['no']}")
    console.print(f"  [cyan]Already scheduled:[/cyan] {stats['scheduled']}")
    console.print(f"  [magenta]Message:[/magenta] {stats['message']}")


if __name__ == "__main__":
    main()
