"""Owner-scoped vocabulary. Suggestions have no effect until explicitly approved."""
from collections import Counter
from contextlib import contextmanager
import json
from pathlib import Path
import re
import sqlite3

import meeting_report as report

ACRONYM = re.compile(r'\b[A-Z][A-Z0-9]{1,9}\b')
EXPANSION = re.compile(r'\b((?:[A-Za-z][A-Za-z-]*\s+){1,7}[A-Za-z][A-Za-z-]*)\s*\(([A-Z][A-Z0-9]{1,9})\)')


def transcript_acronyms(transcript):
    return {term for row in transcript['segments'] if not row.get('excluded_from_recap')
            for term in ACRONYM.findall(row['text'])}


class Vocabulary:
    def __init__(self, path):
        self.path = path
        with self.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS vocabulary (
                owner TEXT NOT NULL, observed TEXT NOT NULL, replacement TEXT NOT NULL,
                approved INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(owner, observed, replacement))""")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def _suggest(db, owner, observed, replacement):
        if not isinstance(observed, str) or not isinstance(replacement, str):
            raise ValueError('Enter an observed term and a correction.')
        observed, replacement = observed.strip(), replacement.strip()
        if not owner or not observed or not replacement or len(observed) > 80 or len(replacement) > 160:
            raise ValueError('Enter an observed term and a correction within the field limits.')
        if any(c in observed + replacement for c in '\r\n\0') or observed == replacement:
            raise ValueError('A correction must differ from the observed term and fit on one line.')
        db.execute("INSERT OR IGNORE INTO vocabulary VALUES (?,?,?,0)", (owner, observed, replacement))
        return observed, replacement

    def suggest(self, owner, observed, replacement):
        with self.connect() as db:
            self._suggest(db, owner, observed, replacement)

    @staticmethod
    def _approve(db, owner, observed, replacement):
        if not isinstance(observed, str) or not isinstance(replacement, str) or not db.execute(
            "SELECT 1 FROM vocabulary WHERE owner=? AND observed=? AND replacement=?",
            (owner, observed, replacement),
        ).fetchone():
            raise ValueError('Save the suggestion before approving it.')
        db.execute("UPDATE vocabulary SET approved=(replacement=?) WHERE owner=? AND observed=?",
                   (replacement, owner, observed))

    def approve(self, owner, observed, replacement):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            self._approve(db, owner, observed, replacement)

    @staticmethod
    def _entries(db, owner):
        return [dict(observed=o, replacement=r, approved=bool(a)) for o, r, a in db.execute(
            "SELECT observed,replacement,approved FROM vocabulary WHERE owner=? ORDER BY observed,replacement", (owner,))]

    def entries(self, owner):
        with self.connect() as db:
            return self._entries(db, owner)

    def meeting_review(self, owner, path, transcript, revision, change=None):
        """Project the current reviewer vocabulary alongside meeting acronym detection."""
        return self.review(owner, transcript_acronyms(transcript), revision, change, Path(path))

    def review(self, owner, detected, revision=None, change=None, path=None):
        with self.connect() as db:
            # Serialize projection writes with vocabulary changes, including CLI writes.
            db.execute('BEGIN IMMEDIATE')
            if change is not None:
                observed, replacement = change.get('observed'), change.get('replacement')
                if change.get('action') == 'suggest':
                    observed, replacement = self._suggest(db, owner, observed, replacement)
                    previous = change.get('previous')
                    if isinstance(previous, str) and previous != replacement:
                        db.execute("DELETE FROM vocabulary WHERE owner=? AND observed=? AND replacement=? AND approved=0",
                                   (owner, observed, previous))
                elif change.get('action') == 'approve':
                    self._approve(db, owner, observed, replacement)
                else:
                    raise ValueError('Choose Save suggestion or Approve correction.')
            projection = dict(revision=revision, detected=sorted(detected), entries=self._entries(db, owner))
            if path is not None and (change is not None or path.exists()):
                try:
                    current = json.loads(path.read_text(encoding='utf-8'))
                except (FileNotFoundError, ValueError):
                    current = None
                if current != projection:
                    report.save(path, projection)
        return projection

    def detect(self, owner, texts):
        found = Counter()
        approved = self.entries(owner)
        known = {entry['replacement'] for entry in approved
                 if entry['approved'] and ACRONYM.fullmatch(entry['replacement'])}
        known.update(entry['observed'] for entry in approved
                     if entry['approved'] and ACRONYM.fullmatch(entry['observed']))
        for text in texts:
            found.update(ACRONYM.findall(text))
            for expansion, acronym in EXPANSION.findall(text):
                words = expansion.split()[-len(acronym):]
                if ''.join(word[0].upper() for word in words) == acronym:
                    self.suggest(owner, acronym, ' '.join(words))
        for observed, count in found.items():
            if count < 2 or len(observed) < 3 or observed in known:
                continue
            close = [term for term in known if len(term) == len(observed)
                     and sum(left != right for left, right in zip(term, observed)) == 1]
            if len(close) == 1:
                self.suggest(owner, observed, close[0])
        return sorted(found)
