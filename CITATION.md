# Citations & Attribution

All skills, engineering heuristics, algorithms, rankings, and reference playbooks in this repository are distilled from and cite the classic textbook:

> **Jones, Neil D., Carsten K. Gomard, and Peter Sestoft** (with chapters by **Lars Ole Andersen** and **Torben Mogensen**). *Partial Evaluation and Automatic Program Generation*. Prentice Hall International Series in Computer Science (C.A.R. Hoare, Series Editor), 1993. ISBN `0-13-020249-5`.

## Copyright & Official Free Electronic Edition

Originally published by Prentice Hall International in 1993. In 1999, copyright reverted to the authors (**Copyright © 1999 Neil D. Jones, Carsten K. Gomard, and Peter Sestoft**), who kindly made the complete electronic edition freely downloadable online:

- **Peter Sestoft's ITU Book Page**: <https://www.itu.dk/people/sestoft/pebook/pebook.html> (mirror: <https://raspi.itu.dk/people/sestoft/pebook/index.html>)
- **Original DIKU/KVL URL (as printed in the 1999 PDF)**: `http://www.dina.kvl.dk/~sestoft/pebook/pebook.html`
- **UT Austin Academic Mirror (PDF)**: <https://www.cs.utexas.edu/~novak/jonesgomardsestoft.pdf>

This repository does **not** redistribute the PDF or verbatim textbook text. Every skill file and reference document is original distilled engineering guidance with exact chapter, section, and book page citations pointing back to the authors' work.

## Chapter-Specific Contributor Attribution

In addition to the three primary authors (Jones, Gomard & Sestoft), two specialist chapters were authored by DIKU contributors and are explicitly attributed throughout the skills and ranked ledger:

- **Chapter 9 — Partial Evaluation for Prolog (pp. 192–203)**: **Torben Mogensen** (with Anders Bondorf on Logimix; DIKU, University of Copenhagen).
- **Chapter 11 — Partial Evaluation for the C Language (pp. 229–259)**: **Lars Ole Andersen** (DIKU, University of Copenhagen; author of C-mix).
- **Chapter 10 — Aspects of Similix (pp. 204–228)**: Covers the **Similix** partial evaluator created by **Anders Bondorf** (DIKU, University of Copenhagen).

## BibTeX

### Book

```bibtex
@book{jones1993partial,
  author    = {Jones, Neil D. and Gomard, Carsten K. and Sestoft, Peter},
  title     = {Partial Evaluation and Automatic Program Generation},
  publisher = {Prentice Hall International},
  series    = {Prentice Hall International Series in Computer Science},
  year      = {1993},
  isbn      = {0-13-020249-5},
  note      = {With chapters by Lars Ole Andersen and Torben Mogensen. Electronic edition freely available since 1999.}
}
```

### Specialist Chapters

```bibtex
@incollection{mogensen1993prolog,
  author    = {Mogensen, Torben},
  title     = {Partial Evaluation for {Prolog}},
  booktitle = {Partial Evaluation and Automatic Program Generation},
  editor    = {Jones, Neil D. and Gomard, Carsten K. and Sestoft, Peter},
  chapter   = {9},
  pages     = {192--203},
  publisher = {Prentice Hall International},
  year      = {1993},
  isbn      = {0-13-020249-5}
}

@incollection{andersen1993c,
  author    = {Andersen, Lars Ole},
  title     = {Partial Evaluation for the {C} Language},
  booktitle = {Partial Evaluation and Automatic Program Generation},
  editor    = {Jones, Neil D. and Gomard, Carsten K. and Sestoft, Peter},
  chapter   = {11},
  pages     = {229--259},
  publisher = {Prentice Hall International},
  year      = {1993},
  isbn      = {0-13-020249-5}
}
```

### This Open-Source Skill Pack

```bibtex
@software{lopez2026partial_eval_skills,
  author  = {L{\'o}pez, Pedro},
  title   = {partial-eval-skills: Agent Skills Distilled from Jones, Gomard \& Sestoft (1993)},
  year    = {2026},
  license = {MIT},
  note    = {Distilled engineering skills and ranked coverage ledger citing Jones, Gomard, and Sestoft (1993).}
}
```
