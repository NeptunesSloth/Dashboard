"""The start command from before the rename, kept working: ``python -m sect_academy`` runs the app as
``python -m nereid`` does, after saying once that the command has changed.

A module file, not a package: the app lives in ``nereid/``, and nothing else answers to the old name.
"""
import sys

print("The command is now: python -m nereid (to validate the courses: python -m nereid.packs)", file=sys.stderr)

if __name__ == "__main__":
    from nereid.app import main

    main()
