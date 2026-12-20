<div align="center">

# Stellaris Blender Pipeline

**Start from OBJ/FBX with raw textures, or existing Blender assets. Build qualified Stellaris assets with evidence.**

Texture packing, materials, locators, existing rigs and animation, native export and staged verification in one auditable flow.

[![简体中文](https://img.shields.io/badge/lang-%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-red.svg)](readme.md)
[![English](https://img.shields.io/badge/lang-English-blue.svg)](readme.en.md)
[![release](https://img.shields.io/github/v/release/Aa728848/stellaris-blender-pipeline?style=flat&label=release&color=E0A84B)](https://github.com/Aa728848/stellaris-blender-pipeline/releases)
[![license](https://img.shields.io/badge/license-GPL--3.0--or--later-57B8A8.svg)](license.txt)
[![Blender](https://img.shields.io/badge/Blender-5.2.2%20LTS%20%7C%205.3.1-F5792A.svg)](docs/blender-addon.en.md)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB.svg)](docs/pipeline.md)

<img src="docs/assets/pdxflow-overview.svg" alt="Stellaris Blender Pipeline: inspect, process, gate, export, verify" width="100%" />

</div>

## One workflow, three participants

| Entry point | What it is for |
| --- | --- |
| **Blender add-on** `io_pdx_mesh for Blender` | Browse game and mod assets in the sidebar, then import, edit and export models, skeletal animation, locators and particle previews. |
| **Automation layer** `pdxflow` | Accepts OBJ/FBX plus raw textures through an explicit recipe for DDS processing, materials, locators and existing rigs/animation, then stages a mod. Also inventories or rebuilds existing Stellaris assets and verifies with CWTools. |
| **AI-in-the-loop workflow** | The user sets direction and acceptance. AI may author Blender scripts for modeling, rigging, skinning and animation; pdxflow handles deterministic conversion, export and evidence; humans own art and in-game acceptance. |

## Installation

### Automation layer

Download a source archive from [Releases](https://github.com/Aa728848/stellaris-blender-pipeline/releases), then provide Python 3.13, Pillow, NumPy, Blender and ImageMagick with a DDS coder.

```powershell
pip install -r requirements.txt
python -m pdxflow doctor
```

You can also ask AI to inspect the environment first. It reads the [installation reference](.agents/skills/stellaris-blender-pipeline/references/installation.md) (Chinese) and fills only the gaps. Detailed guides are currently maintained in Chinese.

### Blender add-on

In Blender, open `Edit > Preferences > Get Extensions > Install from Disk...` and select the repository root containing `blender_manifest.toml`, then enable the add-on and restart. See the [add-on guide](docs/blender-addon.en.md) for requirements, features and limitations.

## Let AI drive it

> Use the stellaris-blender-pipeline skill to inspect this gfx for missing textures, shader compatibility, animation and skinning. Read only; do not modify the source mod.

AI routes the request through the [skill entry](.agents/skills/stellaris-blender-pipeline/SKILL.md). Writes go to a new output directory. Unverified shaders, missing references, unapproved candidates and unweighted vertices are not silently treated as passing.

## What backs the claims

- **Raw models can be qualified too.** A textured OBJ produces a new staged mod. An FBX with a two-bone skin and animation retains weights, animated channels and locators after export/reimport and passes CWTools. Rebuilt ship, vanilla additive and portrait assets also pass real round trips.
- **Approximations are labelled.** PBR channels follow shipped HLSL; additive, portrait and Blender lighting remain explicitly approximate. Unknown shaders are refused by default.
- **Evidence is reviewable.** Host tests, numerical error, the multi-material skin fixture and remaining in-game acceptance work are recorded in the [pipeline guide](docs/pipeline.md) and [changelog](CHANGELOG.md).

## Documentation

| Guide | Contents |
| --- | --- |
| [pdxflow pipeline](docs/pipeline.md) | Command map, channel equations, shader profiles, candidate gates, releases and qualification limits (Chinese) |
| [AI-in-the-loop workflow](docs/ai-workflow.md) | Roles, authoring scope, deterministic verification, bounded repair and human acceptance (Chinese) |
| [From OBJ / FBX to Stellaris assets](docs/source-ingestion.md) | Recipe fields, raw texture processing, material/locator/rig mappings, outputs and in-game limits (Chinese) |
| [Blender add-on guide](docs/blender-addon.en.md) | Model and particle preview, animation/locator fixes, known limits, version and credits |
| [Usage notes](使用注意事项.md) | Export options, bone names, axes, frame rate, particle fields and in-game debugging (Chinese) |
| [AI Skill](.agents/skills/stellaris-blender-pipeline/SKILL.md) | Task routing, installation, texture and asset workflows, safety rules (Chinese) |
| [Qualification baseline](docs/qualification.md) | Original Blender release and animation regression scope (Chinese) |
| [Contributor guide](AGENTS.md) | Development contracts, verification, releases and documentation style (Chinese) |
| [Changelog](CHANGELOG.md) | Additions, fixes and exclusions by version (Chinese) |

## License and credits

This fork keeps the upstream [io_pdx_mesh](https://github.com/ross-g/io_pdx_mesh) GPL-3.0-or-later license; see [license.txt](license.txt). Thanks to El Tyranos and CK3 Community Flavor Pack, and to JetBrains for the open-source PyCharm license.
