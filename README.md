# ChopScene skill for Claude Code

Turns one long video into short vertical clips with titles and captions, ready for TikTok, Reels and Shorts.

You give it a podcast, interview, talk or YouTube link. Claude finds the best moments, names them and checks the finished clips. Your own computer does the listening and cutting. **No API keys**: Claude works inside your own Claude Code session and uses your own Claude plan.

**Contents:** [Features](#features) · [What you need](#what-you-need) · [Install](#install) · [Use](#use) · [Designs](#designs) · [Options for a video](#options-for-a-video) · [Change a finished clip](#change-a-finished-clip) · [Settings](#settings) · [Where your clips are](#where-your-clips-are) · [If something goes wrong](#if-something-goes-wrong) · [Privacy](#what-leaves-your-computer) · [Update and remove](#update-and-remove)

## Features

- **Claude finds the moments.** It reads the whole transcript, picks parts that make sense on their own and writes a title for each.
- **You approve first.** Play, untick, rename or retime the moments, or ask for others ("funnier moments"), before any clip is made.
- **Claude checks the result.** It looks at the finished clips and corrects a bad one once.
- **Six designs**, all in 1080 × 1920 for phones.
- **Captions** made from the speech, and an optional title on the picture.
- **Even sound.** Quiet and loud recordings come out at the same level, the one TikTok, Reels and Shorts use.
- **Text for your post.** Claude writes a caption and hashtags for a finished clip when you ask for it.
- **Subtitle file** (SRT) for every finished clip.
- **Follows the speaker**, so the person talking stays in the frame.
- **Your own logo and trailing video**, if you want them.
- **A page or the chat.** Use the ChopScene page in your browser, or just talk to Claude.
- **Works with your computer.** It adjusts how much it does at once to the free memory and processor.
- **Nothing is lost.** Cancel, close or restart at any time and carry on later.

## What you need

- Windows 10 or 11 (Mac later)
- [Claude Code](https://claude.com/claude-code), in the terminal or in the Claude desktop app
- [Python](https://www.python.org/downloads/) 3.12 or newer. Tick **Add Python to PATH** when you install it.
- About 3 GB of free space. ChopScene installs its own packages (and ffmpeg, if you do not have it) and asks before it does.

## Install

Choose one way.

**Let Claude do it.** Paste this into Claude Code:

> Install this skill for me: https://github.com/nawaid-zaman/ChopScene-skills

**Two commands** in Claude Code:

```
/plugin marketplace add nawaid-zaman/ChopScene-skills
/plugin install chopscene@chopscene-skills
```

**By hand.** Click **Code**, then **Download ZIP** on GitHub. Unpack it and double-click `install.bat`.

## Use

1. Open Claude Code in the folder where you want your clips.
2. Type `/chopscene`, or say "chop this video". After the two-command install the name is `/chopscene:chopscene`.
3. Claude offers to open the ChopScene page. Add a video or a link, choose a design and click **Chop**.
4. Look at the moments Claude picked. Untick, rename or change them, or ask for others. Then click **Make clips**.
5. The clips appear on the page and in your folder. Click **I'm done** when you have finished.

You can also say no to the page and do everything in the chat.

**Keep Claude Code open while a video is being made.** If it was closed, the page says that Claude is not connected. Open Claude Code in the same folder and say "continue chopping". Finished work is kept.

### What you can say in the chat

- "Chop this video: C:\Videos\podcast.mp4", or a YouTube link instead of the file
- "Use the Cinema design and make short clips"
- "Keep 1 and 3, and find something funnier"
- "Don't ask me before making clips"
- "Write the post text for clip 2", "Give me the subtitles of clip 1 as a file"
- "Continue chopping", "Restart ChopScene"

## Designs

| Design | What it looks like |
|---|---|
| **Creator Pop** (default) | Full screen with big word-by-word captions, no title |
| **Full Bleed** | The video fills the whole screen, title on top |
| **Blur Frame** | The whole picture in front of a blurred copy of itself |
| **Cinema** | Black bars, thin amber lines, elegant captions |
| **Aurora** | The video in a frame on a slowly moving, colourful background |
| **Signature** | Square picture on a dark background, your logo and the title above, captions below |

You can change the design later, for one clip or for all of them.

## Options for a video

| Option | Choices |
|---|---|
| **Video** | MP4, MOV, MKV, AVI, WEBM or M4V, or a YouTube link with a choice of quality |
| **Clip length** | Short (20 to 60 s), Standard (30 to 120 s), Long (1 to 3 min), Story (1 to 5 min) |
| **Kind of video** | Podcast, lecture, tutorial, story, panel or speech, and a note for Claude. Helps it choose better. |
| **Transcription quality** | Tiny, Base, Small (default), Medium, Large. Bigger is more accurate but slower. |
| **Video quality** | Better (sharper) or Standard (faster, smaller files) |
| **Finishing** | Captions, title, follow the speaker, trailing video |
| **Test run** | Uses only the first 5 minutes and makes one clip. A quick way to try things. |

## Change a finished clip

Click **Edit** on a clip to change its title, start, end or design, switch captions or the title off, move the picture, write the captions again with another speech model, or ask Claude for a new title. **Add a clip** makes one from any part of the video that you choose yourself.

You also find there:

- **Post text**: click **Write post text** and Claude writes a caption and hashtags to paste next to the video when you post it. Change it as you like and click **Copy**. It is not shown in the video.
- **Download**: the finished clip, the raw cut without any design, or the **subtitles** as an SRT file for YouTube and video editors.

## Where your clips are

```
your folder
└─ ChopScene
   ├─ Podcast 1
   │    First clip.mp4
   │    Second clip.mp4
   └─ Podcast 2
        Another clip.mp4
```

Each video has its own folder. A hidden folder called `.work` inside it holds a copy of the original video and the transcript, so that you can edit clips later. If your folder is a Git project, Git ignores the ChopScene folder, so your videos are not uploaded by accident.

## Settings

Click **Settings** on the page:

- **Ask me before making clips**: on. Switch it off and Claude's choice goes straight through.
- **Check the finished clips**: on. Claude looks at every clip and corrects a bad one once.
- **Logo** and **trailing video**: empty until you add your own. A trailing video is only added when you switch it on.
- Speed, speech recognition, face detector and an optional AI upscaler ([Upscayl](https://github.com/upscayl/upscayl-ncnn), AGPL-3.0, downloaded only if you ask for it).

## If something goes wrong

| What you see | What to do |
|---|---|
| "Claude is not connected" or "ChopScene has stopped" | Open Claude Code in the same folder and say "continue chopping". |
| `/chopscene` is not in the list | Start a new Claude Code session. After the two-command install, use `/chopscene:chopscene`. |
| Python is missing or too old | Install Python 3.12 or newer and tick **Add Python to PATH**. Then open Claude Code again. |
| Claude finds no moments | Choose another clip length, or tell Claude in the note what the video is about. |
| The video has no sound | ChopScene chooses by what is said, so it needs a video with speech. |
| It is slow | Choose a smaller speech model and Standard video quality. The first video also takes longer, because the speech model is downloaded. |

## What leaves your computer

The video stays on your computer. Claude reads the transcript and sees small pictures of the finished clips, like anything else you show it in Claude Code. Only use videos you have the right to use.

## Update and remove

- **Update:** ask Claude to update the skill, use `/plugin marketplace update chopscene-skills`, or download again and run `install.bat`.
- **Remove:** `/plugin uninstall chopscene@chopscene-skills`, or delete the folder `.claude\skills\chopscene` in your user folder. To free the space of its packages too, delete the folder `.chopscene` in your user folder. Your clips are not touched.

## For developers

```
skills/chopscene/
  SKILL.md               what Claude does
  scripts/chopscene.py   the commands Claude uses (setup, start, wait, answer, ...)
  app/                   the local server: desk.py (questions for Claude), brain.py (what is asked and how answers are
                         read), jobs.py (the workflow), render.py (the six designs), transcribe.py, tracking.py, ...
  web/                   the page
```
