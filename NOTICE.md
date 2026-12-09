# NOTICE

**OmniMCP** — Copyright (c) 2025 Ibrahima BA — MIT License
(see `LICENSE`).

This repository is a **modified snapshot** of
[OmniMCP](https://github.com/milkymap/omnimcp), maintained by
**Marco Andreacchio** ([marcoand75](https://github.com/marcoand75)).

## Modifiche rispetto all'upstream / Changes from upstream

- `src/omnimcp/__init__.py`: on Windows the asyncio event loop is set to
  `WindowsSelectorEventLoopPolicy()` before `asyncio.run(...)` in the `index` and
  `serve` commands, removing the pyzmq `RuntimeWarning`
  ("Proactor event loop does not implement add_reader...").

## Compatibilità licenza / License compatibility

The upstream project is MIT-licensed; redistribution with modifications is allowed
provided that the original copyright notice and license are retained — both are
preserved in `LICENSE`. This file records the derivation and the changes, per the
MIT requirement to state significant modifications.

## Uso / Usage

Consumed as a vendored path dependency by
[OmniMCP-Studio](https://github.com/marcoand75/omnimcp-studio) (`vendor/omnimcp`).
Keep the two copies aligned: edit here, then copy `src/omnimcp` into the Studio
deployment folder.