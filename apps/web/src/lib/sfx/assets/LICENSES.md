# CC0 source archives

Downloaded with User-Agent `xalians-research/1.0`. No downloaded code was executed.

## impact-sounds

Page: https://kenney.nl/assets/impact-sounds

Archive: https://kenney.nl/download/6173736574732f696d706163742d736f756e6473/d3e932f39f02a47a496cbdc5f1c2dedca19f667bec290bba1593d0c4140e8853?expires=1796161594

SHA-256: `029d734af1582474edf3a694d1b0cebc97c1c152f2f39fa34d4c2bafc5de77f8`

```text


	Impact Sounds (1.0)

	Created/distributed by Kenney (www.kenney.nl)
	Creation date: 19-12-2019

			------------------------------

	License: (Creative Commons Zero, CC0)
	http://creativecommons.org/publicdomain/zero/1.0/

	This content is free to use in personal, educational and commercial projects.

	Support us by crediting Kenney or www.kenney.nl (this is not mandatory)

			------------------------------

	Donate:   http://support.kenney.nl
	Request:  http://request.kenney.nl
	Patreon:  http://patreon.com/kenney/

	Follow on Twitter for updates:
	http://twitter.com/KenneyNL
```

## sci-fi-sounds

Page: https://kenney.nl/assets/sci-fi-sounds

Archive: https://kenney.nl/download/6173736574732f7363692d66692d736f756e6473/109dc44697121883fbb82e25f29b138b879e4f8dab6cc11e5897e0998940b669?expires=1796161597

SHA-256: `119340f351a5098ad814f78719438c0da355a9ce8a4c8a3af6a8d48aa3d49e04`

```text


	Sci-Fi Sounds (1.0)

	Created/distributed by Kenney (www.kenney.nl)
	Creation date: 11-10-2020

			------------------------------

	License: (Creative Commons Zero, CC0)
	http://creativecommons.org/publicdomain/zero/1.0/

	This content is free to use in personal, educational and commercial projects.

	Support us by crediting Kenney or www.kenney.nl (this is not mandatory)

			------------------------------

	Donate:   http://support.kenney.nl
	Patreon:  http://patreon.com/kenney/

	Follow on Twitter for updates:
	http://twitter.com/KenneyNL
```

## interface-sounds

Page: https://kenney.nl/assets/interface-sounds

Archive: https://kenney.nl/download/6173736574732f696e746572666163652d736f756e6473/068826a14c606b441e6efd0bbd7badda32083c0ce1de49a25b353257c6031ecf?expires=1796161599

SHA-256: `f2193d072726d6758a5f7871b2dcc54dcce0d5c35c6f0a62f92549b327c81232`

```text


	Interface Sounds (1.0)

	Created/distributed by Kenney (www.kenney.nl)
	Creation date: 11-02-2020

			------------------------------

	License: (Creative Commons Zero, CC0)
	http://creativecommons.org/publicdomain/zero/1.0/

	This content is free to use in personal, educational and commercial projects.

	Support us by crediting Kenney or www.kenney.nl (this is not mandatory)

			------------------------------

	Donate:   http://support.kenney.nl
	Patreon:  http://patreon.com/kenney/

	Follow on Twitter for updates:
	http://twitter.com/KenneyNL
```

## rpg-audio

Page: https://kenney.nl/assets/rpg-audio

Archive: https://kenney.nl/download/6173736574732f7270672d617564696f/7167e08cb2ecabed42512571062b914e7260f9df71d0c7af48309fbebc5091f8?expires=1796161602

SHA-256: `6dbeaf8544da958d8f2adcb4a4a4b76c1ade34a05f8ab9edccd327da7375f38b`

```text


	RPG Audio

	by  Kenney Vleugels (Kenney.nl)

			------------------------------

	License (Creative Commons Zero, CC0)
	http://creativecommons.org/publicdomain/zero/1.0/

	You may use these assets in personal and commercial projects.
	Credit (Kenney or www.kenney.nl) would be nice but is not mandatory.

			------------------------------

	Donate:   http://support.kenney.nl
	Request:  http://request.kenney.nl

	Follow on Twitter for updates:
	@KenneyNL
```

## Approved listening picks (December 1, 2026)

All Kenney sources below are CC0-1.0: https://creativecommons.org/publicdomain/zero/1.0/. No OpenGameArt sources are used. The original heal bell rise was generated for Xalians. Its generation script and all processing scripts remain external and are not committed.

| Event | Source and pack | License | Approved processing |
|---|---|---|---|
| heal | Generated for Xalians: heal-H (Xalians synthesis); script `C:\dev\art-data\xalians-platform\powerworks\sound\synth-4\synthesize.py` | Generated for Xalians | Trim silence, linear gain to -16 LUFS, lookahead transient control only if needed, then exact game output graph. |
| statusApplied | Kenney: Audio/laserRetro_004.ogg (sci-fi-sounds) [source](https://kenney.nl/assets/sci-fi-sounds) | CC0-1.0 | Trim -55 dBFS, 2.0 ms attack fade, 12 ms release fade, gain calibrated to -16 LUFS, mono 44.1 kHz 96 kbps MP3; unchanged runtime output graph. |
| statusResisted | Kenney: Audio/error_001.ogg (interface-sounds) [source](https://kenney.nl/assets/interface-sounds) | CC0-1.0 | Exact existing round 2 runtime MP3, no re-encode; output is rendered through the unchanged game output graph. |
| chargeStart | Generated for Xalians from Kenney CC0: Audio/laserLarge_003.ogg (sci-fi-sounds) [source](https://kenney.nl/assets/sci-fi-sounds); script `C:\dev\art-data\xalians-platform\powerworks\sound\synth-5\build.py` | CC0-1.0 | Overlapping 80 ms grains from laserLarge_003 body with accelerating pitch, backed by the same source cycle sweep; rising intensity; 18 ms terminal fade. |
| chargeRelease | Kenney: Audio/laserLarge_003.ogg (sci-fi-sounds) [source](https://kenney.nl/assets/sci-fi-sounds) | CC0-1.0 | Trim -55 dBFS, 2.0 ms attack fade, 12 ms release fade, gain calibrated to -16 LUFS, 0.6 tanh transient soft limit, mono 44.1 kHz 96 kbps MP3; unchanged runtime output graph. |
| chargeBroken | Kenney: Audio/laserSmall_004.ogg (sci-fi-sounds) [source](https://kenney.nl/assets/sci-fi-sounds) | CC0-1.0 | Trim -55 dBFS, 2.0 ms attack fade, 12 ms release fade, gain calibrated to -16 LUFS, 0.6 tanh transient soft limit, mono 44.1 kHz 96 kbps MP3; unchanged runtime output graph. |
| sectorCleared | Kenney: Audio/Steel jingles/jingles_STEEL10.ogg (music-jingles) [source](https://kenney.nl/assets/music-jingles) | CC0-1.0 | Trim -55 dBFS, 2.0 ms attack fade, 12 ms release fade, gain calibrated to -16 LUFS, 0.6 tanh transient soft limit, mono 44.1 kHz 96 kbps MP3; unchanged runtime output graph. |
| victory | Kenney: Audio/Steel jingles/jingles_STEEL02.ogg (music-jingles) [source](https://kenney.nl/assets/music-jingles) | CC0-1.0 | Trim -55 dBFS, 2.0 ms attack fade, 12 ms release fade, gain calibrated to -16 LUFS, 0.6 tanh transient soft limit, mono 44.1 kHz 96 kbps MP3; unchanged runtime output graph. |
| defeat | Kenney: Audio/Steel jingles/jingles_STEEL07.ogg (music-jingles) [source](https://kenney.nl/assets/music-jingles) | CC0-1.0 | Trim -55 dBFS, 2.0 ms attack fade, 12 ms release fade, gain calibrated to -16 LUFS, 0.6 tanh transient soft limit, mono 44.1 kHz 96 kbps MP3; unchanged runtime output graph. |
| runStart | Kenney: Audio/Steel jingles/jingles_STEEL15.ogg (music-jingles) [source](https://kenney.nl/assets/music-jingles); script `C:\dev\art-data\xalians-platform\powerworks\sound\synth-5\build.py` | CC0-1.0 | Complete allowed Kenney steel drum figure; activity trim, 2 ms onset and 12 ms end fade; loudness calibration. |
| bossArrives | Kenney: Audio/Steel jingles/jingles_STEEL12.ogg (music-jingles) [source](https://kenney.nl/assets/music-jingles); script `C:\dev\art-data\xalians-platform\powerworks\sound\synth-5\build.py` | CC0-1.0 | Complete allowed steel drum figure played at 0.80x rate for a lower, heavier register; activity trim, 2 ms onset and 12 ms end fade; loudness calibration. |

Primaries encode the approved rendered WAV directly at mono 44.1 kHz / 96 kbps MP3 with no gain change. statusResisted keeps its existing error_001 primary byte for byte. Each alternate uses the same reference with a +1 semitone playback-rate variation (1.059463x), resampled to 44.1 kHz and encoded at 96 kbps. The other events retain their existing assets and runtime synthesis. Per-file source hashes, reference hashes and processing are recorded in manifest.json.
