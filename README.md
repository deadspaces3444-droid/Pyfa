# pyfa

[![Build Status](https://github.com/pyfa-org/Pyfa/actions/workflows/build.yml/badge.svg?branch=master)](https://github.com/pyfa-org/Pyfa/actions/workflows/build.yml)

![pyfa](https://user-images.githubusercontent.com/275209/66119992-864be080-e5e2-11e9-994a-3a4368c9fad7.png)

## What is it?

Pyfa, short for **py**thon **f**itting **a**ssistant, allows you to create, experiment with, and save ship fittings without being in game. Open source and written in Python, it is available on any platform where Python 3 and wxWidgets are available, including Windows, macOS, and Linux.

## Latest Version and Changelogs
The latest version along with release notes can always be found on the project's [releases](https://github.com/pyfa-org/Pyfa/releases) page. Pyfa will notify you if you are running an outdated version.

## Installation
Windows, macOS, and Linux users are supplied self-contained builds of pyfa on the [latest releases](https://github.com/pyfa-org/Pyfa/releases/latest) page.

### Third Party Packages
Please note that these packages are maintained by third-parties and are not evaluated by the pyfa developers.

#### macOS
Apart from the official release, there is also a [Homebrew](https://formulae.brew.sh/cask/pyfa) option for installing pyfa on macOS. Simply fire up in terminal:
```
$ brew install --cask pyfa
```

#### Linux Distro-specific Packages
The following is a list of pyfa packages available for certain distributions. 

* Arch: https://aur.archlinux.org/packages/pyfa/
* Gentoo: https://github.com/ZeroPointEnergy/gentoo-pyfa-overlay

## Desktop combat analysis by SomRa

The **«Разбор боя · SomRa»** combat-analysis tab is part of desktop Pyfa. The same native wxPython workspace can be launched separately from a source checkout with `python -m fleet_advisor_3d.standalone`; `fleet_advisor_3d/standalone.spec` builds the independent desktop executable. The standalone analyzer is a focused report viewer, not a replacement fit simulator. It parses killmail reports; missing fit data is not filled with a local Pyfa fit, and it does not invent battle outcomes or fleet sides. Saved fits are not changed automatically. Fresh profiles default to Russian while saved language preferences are preserved. The Russian catalog includes localized EVE ship, faction, ammunition, and product names where appropriate; official names and service brands remain recognizable. Translation edits are AI-assisted and need community proofreading. Both the Pyfa integration and shared standalone code are distributed under GPL-3.0-or-later; attribution and third-party notices are in `fleet_advisor_3d/CREDITS.md`.

## Contribution
If you wish to help with development or you need to run pyfa through a Python interpreter, check out [the instructions](https://github.com/pyfa-org/Pyfa/blob/master/CONTRIBUTING.md).

## Bug Reporting
The preferred method of reporting bugs is through the project's [GitHub Issues interface](https://github.com/pyfa-org/Pyfa/issues). Alternatively, posting a report in the [pyfa thread](https://forums.eveonline.com/t/27156) on the official EVE Online forums is acceptable. Guidelines for bug reporting can be found on [this wiki page](https://github.com/pyfa-org/Pyfa/wiki/Bug-Reporting). 

## License
Pyfa is licensed under the GNU GPL v3.0, see LICENSE

## Resources
* [Development repository](https://github.com/pyfa-org/Pyfa)
* [EVE forum thread](https://forums.eveonline.com/t/27156)
* [EVE University guide using pyfa](https://wiki.eveuniversity.org/PYFA)
* [EVE Online website](http://www.eveonline.com/)

## Contacts:
* Kadesh / DarkPhoenix
    * GitHub: @DarkFenX
    * EVE: Kadesh Priestess
    * Email: phoenix@mail.ru
* Sable Blitzmann
    * GitHub: @blitzmann
    * [TweetFleet Slack](https://www.fuzzwork.co.uk/tweetfleet-slack-invites/): @blitzmann
    * [Gitter chat](https://gitter.im/pyfa-org/Pyfa): @blitzmann
    * Email: sable.blitzmann@gmail.com

## CCP Copyright Notice
EVE Online, the EVE logo, EVE and all associated logos and designs are the intellectual property of CCP hf. All artwork, screenshots, characters, vehicles, storylines, world facts or other recognizable features of the intellectual property relating to these trademarks are likewise the intellectual property of CCP hf. EVE Online and the EVE logo are the registered trademarks of CCP hf. All rights are reserved worldwide. All other trademarks are the property of their respective owners. CCP hf. has granted permission to pyfa to use EVE Online and all associated logos and designs for promotional and information purposes on its website but does not endorse, and is not in any way affiliated with, pyfa. CCP is in no way responsible for the content on or functioning of this program, nor can it be liable for any damage arising from the use of this program.
