#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Scan an already-translated EPUB for paragraphs where English prose leaked
into the Czech (or other target-language) text.

Unlike find_translation_duplicates.py (which compares checkpoint entries to
the ORIGINAL source paragraph by paragraph ID), this script reads the FINAL,
already-exported EPUB directly. That makes it immune to a subtler bug: if the
translation model ever returned a different number/order of items than
paragraphs sent, book_translator.py's old "remap by source order" fallback
could silently assign translated text to the WRONG paragraph ID. In that case
comparing checkpoint[id] to source[id] for the same id can miss the leak,
because the English text that leaked doesn't belong to that id's own source
paragraph. Scanning the rendered result side-steps that entirely.

Usage:
  # Report only:
  python scan_epub_english_leakage.py book_czech.epub

  # Report AND remove matching entries from a checkpoint (by paragraph ID --
  # paragraph IDs are derived only from file+structural path, not content, so
  # they are identical whether computed from the original or translated EPUB):
  python scan_epub_english_leakage.py book_czech.epub --workdir book_czech_work --apply
"""
from __future__ import annotations
import argparse
import collections
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from book_translator import parse_epub, is_nonliterary, read_json, write_json  # noqa: E402

# Deliberately common, unambiguous English function/narrative words that do not
# collide with common Czech words (avoiding short overlaps like "a"/"on"/"za").
ENGLISH_MARKERS = {
    'the','and','was','were','that','this','these','those','with','from',
    'have','has','had','you','your','they','them','their','said','nodded',
    'towards','because','could','would','should','about','into','been',
    'being','which','where','when','what','who','how','why','not','but',
    'for','are','his','her','she','him','out','all','just','than','then',
    'there','here','will','can','did','does','doing','some','more','only',
    'even','back','down','over','after','before','again','still','must',
    'itself','himself','herself','something','anything','nothing','everyone',
}
WORD = re.compile(r"[A-Za-z']+")
CZECH_DIACRITICS = re.compile('[áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ]')


def english_marker_hits(text):
    words = WORD.findall(text)
    ascii_words = [w for w in words if w.isascii()]
    hits = [w for w in ascii_words if w.lower() in ENGLISH_MARKERS]
    return hits, len(words)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('translated_epub', type=Path, help='The exported/translated EPUB to check')
    ap.add_argument('--min-hits', type=int, default=4,
                     help='Minimum count of distinct English marker words in a paragraph to flag it (default 4)')
    ap.add_argument('--workdir', type=Path, help='Workdir of the original translation run (needed for --apply)')
    ap.add_argument('--apply', action='store_true',
                     help='Remove flagged paragraph IDs from --workdir/checkpoint.json so a rerun retranslates them')
    ap.add_argument('--apply-by-chapter', action='store_true',
                     help='With --apply: clear ALL paragraphs of every chapter that has at least one flagged '
                          'paragraph (not just the flagged ones), recommended when flags cluster by chapter '
                          'since that points at a chapter-wide ID-remapping issue rather than isolated errors')
    ap.add_argument('--details', action='store_true', help='Print full text and marker statistics for flagged paragraphs')
    ap.add_argument('--limit', type=int, default=0, help='With --details, limit detailed paragraphs (0 = all)')
    args = ap.parse_args()

    _, _, _, paras, meta = parse_epub(args.translated_epub)
    print(f'Book: {meta["title"]} | {len(paras)} paragraphs scanned\n')

    flagged = []
    for p in paras:
        if is_nonliterary(p):
            continue  # copyright/frontmatter legitimately keeps English names, addresses, titles
        if not CZECH_DIACRITICS.search(p.text):
            continue  # paragraph isn't Czech prose at all (e.g. a fully-untranslated block would show up differently)
        hits, total_words = english_marker_hits(p.text)
        if len(hits) >= args.min_hits:
            flagged.append((p, hits, total_words))

    for i, (p, hits, total_words) in enumerate(flagged):
        print(f'--- {p.id}  (chapter {p.chapter}, {len(hits)} English marker word(s) of {total_words} total)')
        print(f'  english words found: {", ".join(sorted(set(w.lower() for w in hits)))}')
        if args.details and (args.limit <= 0 or i < args.limit):
            ratio = len(hits) / total_words if total_words else 0.0
            assessment = 'LIKELY_ENGLISH_LEAK' if len(set(w.lower() for w in hits)) >= 6 or len(hits) >= 8 or ratio >= 0.20 else 'POSSIBLE_FALSE_POSITIVE'
            print(f'  marker count: {len(hits)}')
            print(f'  unique markers: {len(set(w.lower() for w in hits))}')
            print(f'  marker ratio: {ratio:.1%}')
            print(f'  assessment: {assessment}')
            print('  FULL TEXT:')
            print(p.text)
        else:
            print(f'  TEXT: {p.text[:220]}')
        print()

    print(f'{len(flagged)} paragraph(s) flagged.')
    if not flagged:
        return

    by_chapter = collections.Counter(p.chapter for p,_,_ in flagged)
    total_by_chapter = collections.Counter(p.chapter for p in paras if not is_nonliterary(p))
    print('\nBy chapter (flagged / total literary paragraphs in that chapter):')
    for chapter,count in sorted(by_chapter.items()):
        print(f'  {chapter}: {count} / {total_by_chapter.get(chapter,"?")}')

    if args.apply:
        if not args.workdir:
            ap.error('--apply requires --workdir pointing at the original translation run')
        checkpoint = args.workdir / 'checkpoint.json'
        state = read_json(checkpoint, {})
        if not state or 'translations' not in state:
            ap.error(f'No usable checkpoint found at {checkpoint}')

        if args.apply_by_chapter:
            affected_chapters = set(by_chapter)
            ids_to_clear = {p.id for p in paras if p.chapter in affected_chapters}
            removed = sum(1 for pid in ids_to_clear if state['translations'].pop(pid, None) is not None)
            state.pop('consistency_complete', None)
            write_json(checkpoint, state)
            print(f'\nCleared ALL {removed} paragraph translations across {len(affected_chapters)} affected '
                  f'chapter(s): {", ".join(sorted(affected_chapters))}')
            print(f'Rerun the normal book_translator.py command with --workdir {args.workdir} '
                  'to retranslate these chapters in full and rebuild the EPUB.')
        else:
            removed = 0
            for p, _, _ in flagged:
                if state['translations'].pop(p.id, None) is not None:
                    removed += 1
            state.pop('consistency_complete', None)
            write_json(checkpoint, state)
            print(f'\nRemoved {removed}/{len(flagged)} flagged paragraph(s) from the checkpoint.')
            print(f'Rerun the normal book_translator.py command with --workdir {args.workdir} '
                  'to retranslate these and rebuild the EPUB.')
            if removed < len(flagged) or by_chapter:
                print('Note: if the flagged paragraphs cluster heavily within a few chapters, the underlying '
                      'cause is likely an ID-remapping issue affecting the WHOLE batch, not just these '
                      'paragraphs individually -- consider --apply-by-chapter instead, which clears every '
                      'paragraph in an affected chapter so it gets fully retranslated.')
    else:
        print('\nDry run only. Re-run with --workdir <workdir> --apply to clear flagged paragraphs, '
              'or --apply --apply-by-chapter to clear entire affected chapters (recommended when '
              'flagged paragraphs cluster in a few chapters, since the root cause is often a '
              'chapter-wide ID misalignment rather than isolated bad paragraphs).')


if __name__ == '__main__':
    main()