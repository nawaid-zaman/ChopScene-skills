# ChopScene skill for Claude Code

Turns one long video into short vertical clips with titles and captions, ready for TikTok, Reels and Shorts.

You give it a podcast, interview, talk or YouTube link. Claude finds the best moments, names them and checks the finished clips. Your own computer does the listening and cutting. **No API keys**: Claude works inside your own Claude Code session and uses your own Claude plan.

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

## What leaves your computer

The video stays on your computer. Claude reads the transcript and sees small pictures of the finished clips, like anything else you show it in Claude Code. Only use videos you have the right to use.

## Update and remove

- **Update:** `/plugin marketplace update chopscene-skills`, or download again and run `install.bat`.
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
