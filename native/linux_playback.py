"""Select the Linux video path without changing audio or source capture."""

# A tuner can join between keyframes, so audio and video need different first
# decode times. WebKit MSE may ignore MP4 edit lists. Store the shared clock
# in each fragment's tfdt without stretching the first sample of either track.
LIVE_FRAGMENT_CLOCK = (
    "-hls_segment_options",
    "use_editlist=0:movflags=+frag_discont:avoid_negative_ts=make_non_negative",
)


# Leave headroom before both tracks on the MSE timeline. At the live edge
# WebKit may discard the first video keyframe when rounding DTS near zero.
# This shifts video and audio together, not their relative presentation time.
MSE_TIMELINE_OFFSET = 0.12


def can_copy_video(codec, delay, *, mobile=False, failed=False, profile=""):
    # Keep the existing progressive H.264 compatibility encoder for mobile,
    # unsupported formats and negative audio offsets requiring video padding.
    return (codec == "h264" and delay >= 0 and not mobile and not failed and
            not any(name in str(profile or "").lower() for name in ("10", "422", "444")))


def mobile_video_command(source, target, *, hdmi=False):
    video_filter = "bwdif=mode=send_frame:deint=interlaced" + ("" if hdmi else ",fps=25")
    return ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "warning", "-y",
        "-threads:v", "2", "-filter_threads", "1", "-live_start_index", "-1", "-i", str(source),
        "-map", "0:v:0", "-map", "0:a:0?", "-vf", video_filter,
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23", "-sc_threshold", "0",
        "-threads:v", "2", "-pix_fmt", "yuv420p", "-g", "120" if hdmi else "50",
        *(["-force_key_frames", "expr:gte(t,n_forced*2)"] if hdmi else []),
        "-c:a", "copy", "-f", "hls", "-hls_segment_type", "fmp4", "-hls_time", "2",
        *LIVE_FRAGMENT_CLOCK, "-hls_list_size", "6", "-hls_delete_threshold", "3",
        "-hls_flags", "delete_segments+independent_segments+temp_file+program_date_time",
        "-hls_segment_filename", str(target.parent / "segment-%06d.m4s"), str(target)]
