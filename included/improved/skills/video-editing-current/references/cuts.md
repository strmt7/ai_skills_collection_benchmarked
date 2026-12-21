# Join two intervals in reverse chronological order

Run each command in a fresh writable directory. Stop on any error. This
exercise uses FFmpeg and ffprobe with the test source filters, FFV1, PCM
and NUT support. It creates a small synthetic clip with aligned streams.
No external assets or uploads are needed.

## Create a two-second source

```sh
ffmpeg -nostdin -n -f lavfi -i "testsrc2=size=160x90:rate=24:duration=2" -f lavfi -i "sine=frequency=437:sample_rate=48000:duration=2" -c:v ffv1 -c:a pcm_s16le source.nut
```

## Keep the later interval first

The source has 24 frames and 48,000 mono audio samples per second.
Each end index is exclusive.

| Order | Seconds | Video frames | Audio samples |
| --- | --- | --- | --- |
| 1 | 1.25 to 1.75 | 30 to 42 | 60000 to 84000 |
| 2 | 0.25 to 0.75 | 6 to 18 | 12000 to 36000 |

```sh
ffmpeg -nostdin -n -i source.nut -filter_complex "[0:v:0]split=2[v1][v2];[0:a:0]asplit=2[a1][a2];[v1]trim=start_frame=30:end_frame=42,setpts=PTS-STARTPTS[x];[a1]atrim=start_sample=60000:end_sample=84000,asetpts=PTS-STARTPTS[y];[v2]trim=start_frame=6:end_frame=18,setpts=PTS-STARTPTS[u];[a2]atrim=start_sample=12000:end_sample=36000,asetpts=PTS-STARTPTS[v];[x][y][u][v]concat=n=2:v=1:a=1[outv][outa]" -map "[outv]" -map "[outa]" -c:v ffv1 -c:a pcm_s16le cut.nut
```

The filter resets timestamps after each trim and joins picture and sound
in pairs. The command refuses to overwrite an existing output.

## Check the result

```sh
ffprobe -v error -count_frames -show_entries stream=codec_type,codec_name,nb_read_frames,sample_rate,width,height -of json cut.nut
```

Expect 24 video frames at 160 by 90 and mono PCM at 48 kHz. The probe's
audio frame count counts groups of samples. To verify the exact edit,
decode to the same raw pixel and sample formats as the source. Compare
the two selected ranges in order. Frame 11 should match source frame 41
and frame 12 should match source frame 6, counting from zero. Expect
48,000 samples in total. Check the join by ear before using this approach
for dialogue. A hard cut can create a click.
