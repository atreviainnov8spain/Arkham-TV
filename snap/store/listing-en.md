# Arkham TV

## Store description

Watch free-to-air TV from your aerial on Linux. Pick tonight’s film in the TV Guide, schedule an MP4 recording, or scan a QR code to keep watching the same channel on your phone. Arkham TV runs on ARM64 and 64-bit Intel/AMD computers, in English and Spanish.

**📡 New in 1.12.16 · Hauppauge WinTV-soloHD**

Connect the soloHD USB tuner (2040:8268) and open **Tuner**. With an aerial, scan for DVB-T and DVB-T2 channels. For free-to-air DVB-C, choose **Cable** and enter your operator’s frequency and symbol rate. Pick a channel in Arkham TV to watch it live.

**📺 Live TV and recordings**

- **Plan your evening.** Browse the programme guide, mark favourite channels and save a separate tuning list for each location. Teletext is available on channels that broadcast it.
- **Record a programme.** Start recording during live TV or schedule it from the guide. Automatic quality keeps compatible H.264 video as broadcast, saving CPU. You can also choose a fixed resolution up to 4K. For scheduled recordings, leave Arkham TV open and the computer awake.
- **Watch on your phone.** Select the mobile viewing option and scan the QR code with an iPhone or Android phone on the same Wi-Fi network.

**🎙 Transcribe and explore a broadcast**

Start a live transcript when a guest begins speaking, or transcribe a saved recording afterwards. Ask the local assistant for a summary or a report, then use its timestamp references to find the relevant passage. Export the transcript as plain text or Markdown.

Choose and download speech and chat models in **Settings**. Whisper handles speech recognition. Qwen3 and Bonsai 2 handle chat. Audio, transcripts and questions are processed on your computer.

**🪐 Explore your signal**

In **Signal analysis**, each planet represents a broadcast frequency. Select one to see which channels share it, inspect their audio and video tracks, or tune in. During playback, the stereo meters and spectrum show the audio levels. Adjust the ten-band equalizer or select Standard picture mode to see the captured image without filters.

**🔌 Connect your hardware**

- **USB tuner and aerial.** Use a compatible tuner exposed by Linux in /dev/dvb. Supported examples include the Hauppauge WinTV-soloHD and AVerMedia A835/A835B. Snap Store connects DVB access automatically.
- **Receiver with HDMI output.** Connect the receiver to a USB capture device such as the Elgato Cam Link 4K. Open the HDMI input in Arkham TV and follow the first-use setup. Change channels with the receiver’s remote.

**First use on Ubuntu**

Connect your USB tuner and aerial, open **Tuner** and start a channel scan. In Parallels, assign the USB tuner to Ubuntu first.

**Source code and downloads**
https://github.com/atreviainnov8spain/Arkham-TV

Developed by Óscar Peña de San Antonio · GPL-2.0-or-later
