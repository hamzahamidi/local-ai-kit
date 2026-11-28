# Offline gameplay subtitle check

The Apple Silicon reference Mac used [whisper.cpp 1.9.5 and the pinned Whisper Large V3 Turbo Q5 checkpoint](whisper-apple-silicon.md). The local sample was a synthetic 16 second marble race MP4 with three spoken English commentary lines. The AAC track began at 1.378 seconds. The fixture placed the spoken lines at 1.400, 6.500 and 12.000 seconds on the video timeline.

| Commentary | Fixture audio marker | Final cue |
| --- | ---: | --- |
| The red marble enters the tunnel | 1.400 s | 1.320 to 3.112 s |
| The blue marble takes the lead | 6.500 s | 6.420 to 8.121 s |
| The red marble crosses the finish line | 12.000 s | 11.920 to 14.157 s |

With networking denied, the [recipe](../docs/recipes/subtitles.md) transcribed the first track once and emitted both files in 0.90 seconds on a repeat run. FFprobe parsed three subtitle packets from each file. Cue text, start times and durations matched across both formats. Each cue began 80 ms before the corresponding fixture audio marker, with no overlap or cue beyond the clip.

Native Whisper cue starts were 0.000, 4.000 and 8.000 seconds. The silence adjustment used the three matching audible regions. This checks a clean single track with clear gaps. Continuous game audio, background music and timing in other gameplay languages remain unmeasured.
