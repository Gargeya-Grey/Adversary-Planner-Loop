"""Automated plugin installer for the Gemini / Antigravity harness.

Other harnesses (Claude Code, Cursor, etc.) are not auto-registered here; for
those, install the package (`pip install .`) and invoke `adversary-loop` from
the terminal, or point your harness at the skills/ SKILL.md files manually.
"""

import argparse
import sys
import shutil
import json
from pathlib import Path

SUPPORTED_HARNESSES = ("gemini",)


def install_gemini(repo_root: Path) -> None:
    print("Initializing Adversary Framework Plugin installer for Gemini / Antigravity...")

    # 1. Determine local .gemini directory path
    home = Path.home()
    gemini_dir = home / ".gemini"
    plugins_dir = gemini_dir / "config" / "plugins"
    target_plugin_dir = plugins_dir / "adversary-framework-plugin"

    print(f"Target plugin directory: {target_plugin_dir}")

    try:
        # 2. Create target directories
        target_plugin_dir.mkdir(parents=True, exist_ok=True)
        commands_dir = target_plugin_dir / "commands"
        commands_dir.mkdir(parents=True, exist_ok=True)

        # 3. Write plugin.json
        plugin_meta = {
            "name": "adversary-framework-plugin",
            "version": "1.0.0",
            "description": "Adversarial generator-evaluator loops for optimizing engineering outputs",
            "author": {
                "name": "Antigravity Dev Team"
            },
            "license": "MIT",
            "keywords": [
                "planning",
                "adversary",
                "refinement",
                "evaluator"
            ]
        }
        with (target_plugin_dir / "plugin.json").open("w", encoding="utf-8") as f:
            json.dump(plugin_meta, f, indent=2)
        print("Created plugin.json metadata file.")

        # 4. Write command TOML files
        with (commands_dir / "refine.toml").open("w", encoding="utf-8") as f:
            f.write("# Empty toml to register /refine slash command\n")
        with (commands_dir / "adversary.toml").open("w", encoding="utf-8") as f:
            f.write("# Empty toml to register /adversary slash command\n")
        print("Created slash command registration files (/refine and /adversary).")

        # 5. Copy repository files to target skills subfolder
        skills_dir = target_plugin_dir / "skills"
        if skills_dir.exists():
            shutil.rmtree(skills_dir)

        _ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo")

        # Copy skills directory first
        shutil.copytree(repo_root / "skills", skills_dir, ignore=_ignore)

        # Copy other shared folders/files into the skills directory
        shared_items = ["README.md", "LICENSE", "references", "scripts", "evals", "adversary-loop", "adversary-loop.cmd"]
        for item_name in shared_items:
            src = repo_root / item_name
            dst = skills_dir / item_name
            if src.is_dir():
                shutil.copytree(src, dst, ignore=_ignore)
            elif src.is_file():
                shutil.copy2(src, dst)
        print("Copied skill files to target destination.")

        print("\n" + "=" * 60)
        print("INSTALLATION SUCCESSFUL!")
        print("=" * 60)
        print("The Adversary Framework plugin has been installed in Antigravity.")
        print("Please restart or reload your Antigravity agentic harness.")
        print("\nYou can now trigger the skill using these slash commands:")
        print("  - /refine <request>      -> Create and refine a plan from scratch")
        print("  - /adversary <plan_doc>  -> Put an existing plan through a perfectionist audit")
        print("=" * 60 + "\n")

    except Exception as e:
        print(f"Error during installation: {e}", file=sys.stderr)
        sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description="Install the Adversary Framework plugin.")
    parser.add_argument("--harness", choices=SUPPORTED_HARNESSES, default="gemini",
                        help="Which harness to install for. Only 'gemini' is auto-registered; "
                             "other harnesses use `pip install .` + the adversary-loop command.")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    if not (repo_root / "skills" / "refine" / "SKILL.md").exists():
        print(f"Error: Could not locate skills/refine/SKILL.md in repository root '{repo_root}'. "
              f"Make sure you run this script from the repository.", file=sys.stderr)
        sys.exit(1)

    if args.harness == "gemini":
        install_gemini(repo_root)
    else:
        # Unreachable due to argparse choices, but kept defensive.
        print(f"Harness '{args.harness}' is not auto-registered. Run `pip install .` "
              f"and use the `adversary-loop` command instead.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
