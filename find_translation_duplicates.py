#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Find (and optionally clear) paragraphs where the source-language text leaked
into the translation stored in an existing book_translator.py checkpoint.

This does NOT call any API. It only reads the EPUB + checkpoint.json, flags
suspicious paragraphs with a heuristic, and (with --apply) deletes just those
entries from state['translations'] so that re-running book_translator.py on
the same --workdir will re-translate ONLY the flagged paragraphs (thanks to
its existing "pending = missing translations" resume logic) instead of the
whole book.

Usage:
  # Report only, no changes:
  python find_translation_duplicates.py book.epub --workdir book_czech_work

  # Report AND remove the bad entries from the checkpoint so a normal rerun
  # of book_translator.py retranslates just those paragraphs:
  python find_translation_duplicates.py book.epub --workdir book_czech_work --apply
"""
from __future__ import annotations
import argparse
import difflib
import re
import sys
from pathlib import Path

# Reuse the loader/checkpoint helpers from the main script instead of duplicating them.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from book_translator import parse_epub, chapter_groups, read_json, write_json  # noqa: E402

MARKER = re.compile(r'⟦T\d+⟧')
WORD = re.compile(r"\w+", re.UNICODE)


def strip_markers(text):
    return MARKER.sub('', text or '')


def is_suspicious(source_text, translated_text):
    """Heuristic only -- flags likely candidates for manual/automatic re-check.

    Two independent signals, either is enough:
      1. A long contiguous run of the SAME words (case-insensitive) appears in
         both source and translation, in the same order -- i.e. a chunk of the
         original was copied through untranslated.
      2. The translation is implausibly long relative to the source -- typical
         of "translation + original" concatenation rather than a normal
         translation-length expansion (Czech vs. English is usually well under 1.4x).
    """
    translated_text = strip_markers(translated_text)
    src_words = WORD.findall(source_text.lower())
    tgt_words = WORD.findall(translated_text.lower())
    if not src_words:
        return False, 0, 0.0

    match = difflib.SequenceMatcher(None, src_words, tgt_words).find_longest_match(
        0, len(src_words), 0, len(tgt_words)
    )
    run_ratio = match.size / len(src_words)
    len_ratio = len(translated_text) / max(1, len(source_text))

    run_flag = match.size >= 3 and run_ratio >= 0.5
    length_flag = len(source_text) > 3 and len_ratio > 2.0
    return (run_flag or length_flag), match.size, round(len_ratio, 2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('epub', type=Path)
    ap.add_argument('--workdir', type=Path, required=True, help='Same --workdir used for the original translation run')
    ap.add_argument('--apply', action='store_true',
                     help='Remove flagged paragraphs from the checkpoint so a rerun retranslates them')
    args = ap.parse_args()

    checkpoint = args.workdir / 'checkpoint.json'
    state = read_json(checkpoint, {})
    if not state or 'translations' not in state:
        ap.error(f'No usable checkpoint found at {checkpoint}')

    _, _, _, paras, meta = parse_epub(args.epub)
    translations = state['translations']

    flagged = []
    for p in paras:
        if p.id not in translations:
            continue
        suspicious, run_len, len_ratio = is_suspicious(p.text, translations[p.id])
        if suspicious:
            flagged.append((p, run_len, len_ratio))

    print(f'Book: {meta["title"]} | {len(paras)} paragraphs checked | {len(flagged)} flagged\n')
    for p, run_len, len_ratio in flagged:
        print(f'--- {p.id}  (chapter {p.chapter}, matched-run={run_len} words, len_ratio={len_ratio}x)')
        print(f'  SRC : {p.text[:160]}')
        print(f'  TGT : {strip_markers(translations[p.id])[:160]}')
        print()

    if not flagged:
        print('No suspicious paragraphs found by this heuristic. If you still see mixed-language '
              'text, paste a couple of the affected paragraph IDs/snippets and the heuristic '
              'thresholds can be tuned.')
        return

    if args.apply:
        for p, _, _ in flagged:
            translations.pop(p.id, None)
        # Force a fresh consistency pass too, since it may have been run against
        # the now-removed bad text and marked complete.
        state.pop('consistency_complete', None)
        write_json(checkpoint, state)
        print(f'Removed {len(flagged)} flagged paragraph(s) from the checkpoint.')
        print(f'Rerun the normal book_translator.py command with --workdir {args.workdir} '
              'to retranslate just these paragraphs and rebuild the EPUB.')
    else:
        print('Dry run only -- nothing changed. Re-run with --apply to clear these entries '
              'from the checkpoint so the next book_translator.py run retranslates just them.')


if __name__ == '__main__':
    main()
