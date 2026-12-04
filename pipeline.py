"""
Cryptic puzzle book pipeline — main entry point.

Commands:
  status          Show clue counts per device
  generate        Run generators and print candidate skeletons
  validate        Run validators on all clues in the store
  render          Render PDFs for one or all sections
  add             Add a single clue interactively (prompts for fields)
  edit            Edit an existing clue by ID (prompts, blank keeps current)
  show            Print clues for a device (optionally filtered by status)

Typical workflow per device:
  1. python pipeline.py generate --device anagram
     (prints candidates with fodder — paste into conversation with Claude
      to generate surface text for each skeleton)
  2. Claude produces surface text for each candidate
  3. Paste approved clues into the store via:
     python pipeline.py add --device anagram  (interactive)
     or edit the JSONL directly and run validate to check
  4. python pipeline.py validate
  5. python pipeline.py render --device anagram
"""

import argparse
import json
import sys
import os
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from data import store
from validators.validate import validate, validate_surface


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def cmd_status(_args) -> None:
    s = store.stats()
    total_approved = 0
    print(f"\n{'Device':<14} {'Total':>6} {'Approved':>9} {'Draft':>6} {'Rejected':>9}")
    print("-" * 48)
    for device, counts in s.items():
        print(
            f"  {device:<12} {counts['total']:>6} {counts['approved']:>9} "
            f"{counts['draft']:>6} {counts['rejected']:>9}"
        )
        total_approved += counts["approved"]
    print("-" * 48)
    print(f"  {'TOTAL':<12} {sum(c['total'] for c in s.values()):>6} {total_approved:>9}")
    target = 30 * len(store.DEVICES)
    print(f"\n  Target: {target} approved ({total_approved}/{target})\n")


def cmd_generate(args) -> None:
    device = args.device
    existing = {c["answer"].upper() for c in store.load(device)}
    print(f"\nGenerating candidates for: {device}")
    print(f"Excluding {len(existing)} existing answers\n")

    if device == "anagram":
        from generators.anagram import generate_candidates
    elif device == "hidden":
        from generators.hidden import generate_candidates
    elif device == "charade":
        from generators.charade import generate_candidates
    elif device == "homophone":
        from generators.homophone_double import generate_homophone_candidates as generate_candidates
    elif device == "double_def":
        from generators.homophone_double import generate_double_def_candidates as generate_candidates
    elif device == "reversal":
        from generators.reversal import generate_candidates
    elif device == "deletion":
        from generators.deletion import generate_candidates
    else:
        print(f"Unknown device: {device}")
        return

    candidates = generate_candidates(n=args.n, exclude_answers=existing)

    print(f"{'#':<4} {'Answer':<14} {'Len':>4}  Fodder")
    print("-" * 60)
    for i, c in enumerate(candidates):
        fodder_str = " + ".join(c["fodder"])
        print(f"{i+1:<4} {c['answer']:<14} {c['length']:>4}  {fodder_str}")

    if args.json:
        out = ROOT / "data" / "clues" / f"{device}_candidates.jsonl"
        with open(out, "w") as f:
            for c in candidates:
                f.write(json.dumps(c) + "\n")
        print(f"\nSaved to {out}")


def cmd_validate(_args) -> None:
    print("\nValidating all clues...\n")
    errors = []
    for device in store.DEVICES:
        clues = store.load(device)
        for c in clues:
            ok_m, reason_m = validate(c)
            ok_s, reason_s = validate_surface(c)
            if not ok_m:
                errors.append((c["id"], f"mechanics: {reason_m}"))
            if not ok_s:
                errors.append((c["id"], f"surface: {reason_s}"))

    if errors:
        print(f"  {len(errors)} error(s) found:\n")
        for clue_id, reason in errors:
            print(f"  {clue_id}: {reason}")
    else:
        totals = store.stats()
        total  = sum(c["total"] for c in totals.values())
        print(f"  All {total} clues passed validation.")
    print()


def cmd_render(args) -> None:
    from renderers.pdf import render_section, render_book, OUTPUT_DIR
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print()
    if args.device == "all":
        render_book()
    else:
        out = OUTPUT_DIR / f"section_{args.device}.pdf"
        render_section(args.device, out)
    print()


def cmd_show(args) -> None:
    clues = store.load(args.device)
    if args.status:
        clues = [c for c in clues if c["status"] == args.status]
    print(f"\n{args.device} clues ({len(clues)}):\n")
    for c in clues:
        fodder = " + ".join(c["fodder"])
        print(f"  [{c['id']}] {c['status'].upper():<9} {c['answer']:<12} ({c['length']}) <- {fodder}")
        if args.verbose:
            print(f"    surface: {c['surface']}")
            if c["notes"]:
                print(f"    notes:   {c['notes']}")
    print()


def cmd_book(args) -> None:
    """Print the curated in-book selection and order for one or all devices."""
    devices = [args.device] if args.device else store.DEVICES
    for device in devices:
        selected = store.book_selection(device)
        pool = len(store.approved(device))
        print(f"\n{device} - {len(selected)} in book (of {pool} eligible approved, unreserved)\n")
        for c in selected:
            fodder = " + ".join(c["fodder"])
            print(f"  {c['book_order']:>3}. [{c['id']}] {c['answer']:<12} <- {fodder}")
            if args.verbose:
                print(f"       surface: {c['surface']}")
    print()


def cmd_add(_args) -> None:
    """Interactive single-clue addition."""
    print("\nAdd a clue (Ctrl+C to cancel)\n")
    device = input("device [anagram/hidden/charade/homophone/double_def]: ").strip()
    answer = input("answer: ").strip().upper()
    fodder_raw = input("fodder (comma-separated words): ").strip()
    fodder = [w.strip() for w in fodder_raw.split(",")]
    indicator = input("indicator: ").strip()
    definition = input("definition: ").strip()
    surface = input("surface text (include enumeration): ").strip()
    notes = input("notes (optional): ").strip()

    clue = {
        "device":     device,
        "answer":     answer,
        "length":     len(answer),
        "fodder":     fodder,
        "indicator":  indicator,
        "definition": definition,
        "surface":    surface,
        "status":     "draft",
        "notes":      notes,
        "id":         "",  # assigned by store.append
    }

    ok_m, reason_m = validate(clue)
    ok_s, reason_s = validate_surface(clue)
    if not ok_m:
        print(f"\nMechanics error: {reason_m}")
        return
    if not ok_s:
        print(f"\nSurface error: {reason_s}")
        return

    result = store.append(clue)
    print(f"\nAdded: {result['id']} — {result['answer']}")


def cmd_edit(args) -> None:
    """Interactively edit an existing clue by ID. Blank input keeps the current value."""
    clue = store.get_by_id(args.clue_id)
    if not clue:
        print(f"\nNo clue found with id: {args.clue_id}")
        return

    print(f"\nEditing {args.clue_id} (leave blank to keep current value)\n")

    def prompt(label, current):
        val = input(f"{label} [{current}]: ").strip()
        return val if val else None

    fields = {}

    new_answer = prompt("answer", clue["answer"])
    if new_answer is not None:
        fields["answer"] = new_answer.upper()

    new_fodder = prompt("fodder (comma-separated)", ", ".join(clue["fodder"]))
    if new_fodder is not None:
        fields["fodder"] = [w.strip() for w in new_fodder.split(",")]

    new_indicator = prompt("indicator", clue["indicator"])
    if new_indicator is not None:
        fields["indicator"] = new_indicator

    new_definition = prompt("definition", clue["definition"])
    if new_definition is not None:
        fields["definition"] = new_definition

    new_surface = prompt("surface", clue["surface"])
    if new_surface is not None:
        fields["surface"] = new_surface

    new_status = prompt("status", clue["status"])
    if new_status is not None:
        fields["status"] = new_status

    new_notes = prompt("notes", clue["notes"])
    if new_notes is not None:
        fields["notes"] = new_notes

    if not fields:
        print("\nNo changes made.")
        return

    try:
        result = store.update(args.clue_id, **fields)
        print(f"\nUpdated: {result['id']} — {result['answer']}")
        print(f"  surface: {result['surface']}")
    except (ValueError, KeyError) as e:
        print(f"\nError: {e}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Cryptic puzzle book pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("status", help="Show clue counts per device")

    p_gen = sub.add_parser("generate", help="Generate candidate clue skeletons")
    p_gen.add_argument("--device", choices=store.DEVICES, required=True)
    p_gen.add_argument("--n", type=int, default=60, help="Number of candidates")
    p_gen.add_argument("--json", action="store_true", help="Save candidates to JSONL")

    sub.add_parser("validate", help="Validate all clues in the store")

    p_rend = sub.add_parser("render", help="Render PDFs")
    p_rend.add_argument(
        "--device", choices=store.DEVICES + ["all"], default="all"
    )

    p_show = sub.add_parser("show", help="Print clues for a device")
    p_show.add_argument("--device", choices=store.DEVICES, required=True)
    p_show.add_argument("--status", choices=["draft", "approved", "rejected"])
    p_show.add_argument("--verbose", "-v", action="store_true")

    p_book = sub.add_parser("book", help="Show curated in-book clue selection and order")
    p_book.add_argument("--device", choices=store.DEVICES)
    p_book.add_argument("--verbose", "-v", action="store_true")

    sub.add_parser("add", help="Add a clue interactively")

    p_edit = sub.add_parser("edit", help="Edit an existing clue by ID")
    p_edit.add_argument("clue_id", help="Clue ID, e.g. anagram_014")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        return

    {
        "status":   cmd_status,
        "generate": cmd_generate,
        "validate": cmd_validate,
        "render":   cmd_render,
        "show":     cmd_show,
        "book":     cmd_book,
        "add":      cmd_add,
        "edit":     cmd_edit,
    }[args.command](args)


if __name__ == "__main__":
    main()
