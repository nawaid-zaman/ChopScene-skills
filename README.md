<p align="center"><img src="docs/images/banner.svg" width="100%" alt="ChopScene skill for Claude Code. One long video turns into short vertical clips with captions."></p>

<h3 align="center">Turn one long podcast, interview or talk into short vertical clips with titles and captions, right inside Claude Code.</h3>

<p align="center"><a href="#install"><img src="docs/images/nav-install.svg" width="19.9%" alt="Install"></a><a href="#six-designs"><img src="docs/images/nav-designs.svg" width="19.9%" alt="Designs"></a><a href="#features"><img src="docs/images/nav-features.svg" width="19.9%" alt="Features"></a><a href="#walkthrough"><img src="docs/images/nav-walkthrough.svg" width="19.9%" alt="Walkthrough"></a><a href="#questions"><img src="docs/images/nav-questions.svg" width="19.9%" alt="Questions"></a></p>

<p align="center">
<img src="https://img.shields.io/badge/Claude%20Code-plugin-F5A623?style=flat-square&labelColor=17171A" alt="Claude Code plugin">
<img src="https://img.shields.io/badge/API%20keys-none-F5A623?style=flat-square&labelColor=17171A" alt="No API keys">
<img src="https://img.shields.io/badge/Windows-10%20%7C%2011-F5A623?style=flat-square&labelColor=17171A" alt="Windows 10 and 11">
<img src="https://img.shields.io/badge/Python-3.12%2B-F5A623?style=flat-square&labelColor=17171A" alt="Python 3.12 or newer">
<a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-F5A623?style=flat-square&labelColor=17171A" alt="MIT licence"></a>
</p>

**You need:** Windows 10 or 11, [Claude Code](https://claude.com/claude-code) (in the terminal or the Claude desktop app) with your Claude plan, [Python](https://www.python.org/downloads/) 3.12 or newer, and about 3 GB of free space.

<a id="which-chopscene-is-for-you"></a>
<h3><img src="docs/images/title-which-chopscene-is-for-you.svg" width="100%" alt="Which ChopScene is for you?"></h3>

| | ChopScene skill (this page) | [ChopScene v2](https://github.com/nawaid-zaman/ChopScene-V2) |
|---|---|---|
| **Best if** | you already use Claude Code | you want an app of its own |
| **Who picks the moments** | Claude | DeepSeek, ChatGPT or a local AI |
| **API key** | None. It uses your Claude plan. | Yes, or none with the local AI |

<a id="from-long-to-short"></a>
<h3><img src="docs/images/title-from-long-to-short.svg" width="100%" alt="From long to short"></h3>

<img src="docs/images/before-after.svg" width="100%" alt="Before: a wide video of two speakers. After: a tall clip that follows the person who is talking, with captions.">

A wide video does not fit a phone. ChopScene finds the parts worth sharing, keeps the speaker in the picture and adds captions.

<a id="how-it-works"></a>
<h3><img src="docs/images/title-how-it-works.svg" width="100%" alt="How it works"></h3>

<img src="docs/images/how-it-works.svg" width="100%" alt="The steps from a long video to finished clips, with Claude">

1. **Add a video** or paste a YouTube link.
2. **Your computer listens** and writes down every word.
3. **Claude reads the text**, picks the best moments and writes a title for each.
4. **You approve.** Then the clips are made, and Claude looks at them and corrects a bad one once.

<a id="six-designs"></a>
<h3><img src="docs/images/title-six-designs.svg" width="100%" alt="Six designs"></h3>

<img src="docs/images/designs.svg" width="100%" alt="The same clip shown in the six designs, one after another">

<img src="docs/images/designs-all.svg" width="100%" alt="All six designs side by side: Creator Pop, Full Bleed, Blur Frame, Cinema, Aurora and Signature">

| Design | What it looks like |
|---|---|
| **Creator Pop** (default) | Full screen with big word-by-word captions, no title |
| **Full Bleed** | The video fills the whole screen, title on top |
| **Blur Frame** | The whole picture in front of a blurred copy of itself |
| **Cinema** | Black bars, thin amber lines, elegant captions |
| **Aurora** | The video in a frame on a slowly moving, colourful background |
| **Signature** | Square picture on a dark background, your logo and the title above, captions below |

All of them are 1080 × 1920. You can change the design later, for one clip or for all.

<a id="you-decide-before-any-clip-is-made"></a>
<h3><img src="docs/images/title-you-decide-before-any-clip-is-made.svg" width="100%" alt="You decide before any clip is made"></h3>

<img src="docs/images/approve.webp" width="100%" alt="Recording: moments picked by Claude are played, one is unticked, a title is changed and the clips are made">

Play the moments Claude picked. Untick, rename or change them, or ask for others, for example "funnier moments".

<a id="the-post-text-is-written-for-you"></a>
<h3><img src="docs/images/title-the-post-text-is-written-for-you.svg" width="100%" alt="The post text is written for you"></h3>

<img src="docs/images/post-text.svg" width="100%" alt="Claude writes a caption and hashtags for a clip, ready to copy">

Click **Write post text** and Claude writes a caption and hashtags to paste next to your video. Change it as you like and click **Copy**.

<a id="change-anything-afterwards"></a>
<h3><img src="docs/images/title-change-anything-afterwards.svg" width="100%" alt="Change anything afterwards"></h3>

<img src="docs/images/edit.webp" width="100%" alt="Recording of the Edit panel: changing the title, the length and the design of a clip">

Trim the clip, change the title, choose another design or move the picture. ChopScene makes only that clip again.

<a id="or-just-talk-to-claude"></a>
<h3><img src="docs/images/title-or-just-talk-to-claude.svg" width="100%" alt="Or just talk to Claude"></h3>

<img src="docs/images/chat.svg" width="100%" alt="A chat in Claude Code: the user asks for clips and Claude makes them">

You do not need the page. You can also work in the chat:

- "Chop this video: C:\Videos\podcast.mp4", or a YouTube link instead of the file
- "Use the Cinema design and make short clips"
- "Keep 1 and 3, and find something funnier"
- "Write the post text for clip 2"

<a id="features"></a>
<h3><img src="docs/images/title-features.svg" width="100%" alt="Features"></h3>

- **Claude finds the moments** that make sense on their own.
- **Claude checks the result** and corrects a bad clip once.
- **Follows the speaker**, so the person talking stays in the picture.
- **Shows slides whole** when nobody is in the picture, then goes back to the speaker.
- **Captions and titles**, which you can switch off.
- **Post text** with hashtags, and a **subtitle file** for YouTube and video editors.
- **YouTube links**, with a choice of quality.
- **Your own logo and trailing video**, if you want them.
- **Adapts to your computer.** It does more at once on a strong computer and less on a small one, and shows how long it will take.
- **Nothing is lost.** Cancel or close it and carry on later.

**Even sound.** Quiet and loud recordings come out at the same level.

<img src="docs/images/even-sound.svg" width="100%" alt="Quiet and loud recordings are brought to the same level">

**AI upscale (optional).** Cleaner edges for blocky videos in 360p or 480p. It does not invent new detail.

<img src="docs/images/ai-upscale.svg" width="100%" alt="A blocky, low-quality picture before, and the same picture with cleaner edges after">

<a id="walkthrough"></a>
<h3><img src="docs/images/title-walkthrough.svg" width="100%" alt="Walkthrough"></h3>

1. **Open Claude Code** in the folder where you want your clips.
2. **Type `/chopscene`** or say "chop this video". After the install with two commands it is `/chopscene:chopscene`.
3. **Choose the page or the chat.** Claude asks you.
4. **Add a video**, choose a design and click **Chop**.
5. **Approve the moments** and click the button that makes the clips.
6. Click **Edit** to trim a clip, change its title or design, or write the post text.
7. **Find your clips** in the folder `ChopScene`, and click **I'm done**.

<a href="docs/walkthrough.md"><img src="docs/images/step-clips.webp" width="100%" alt="The page with two finished clips"></a>

**[See every step with pictures →](docs/walkthrough.md)**

<a id="questions"></a>
<h3><img src="docs/images/title-questions.svg" width="100%" alt="Questions"></h3>

<details>
<summary><b>Is it free?</b></summary>

The skill costs nothing extra, but it uses your own Claude plan. A long video uses more of it than a short one.
</details>

<details>
<summary><b>Do I need an API key?</b></summary>

No. Claude works inside your own Claude Code session.
</details>

<details>
<summary><b>Does my video leave my computer?</b></summary>

The video stays on your computer. Claude reads the text of what is said and sees small pictures of the finished clips, like anything else you show it in Claude Code.
</details>

<details>
<summary><b>How long does it take?</b></summary>

That depends on your computer and the length of the video. ChopScene shows an estimate before it starts. For a quick try, switch on **Test run**. Keep Claude Code open while a video is being made.
</details>

<details>
<summary><b>Which languages work?</b></summary>

English is the default. For other languages choose **Auto-detect**. The page itself is in English.
</details>

<details>
<summary><b>Does it work on a Mac?</b></summary>

Not yet. For now it is for Windows only.
</details>

<details>
<summary><b>Where are my clips?</b></summary>

In the folder where you opened Claude Code:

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
</details>

<details>
<summary><b>May I use any YouTube video?</b></summary>

Only use videos you have the right to use.
</details>

<a id="if-something-goes-wrong"></a>
<h3><img src="docs/images/title-if-something-goes-wrong.svg" width="100%" alt="If something goes wrong"></h3>

<details>
<summary><b>Show the most common problems</b></summary>

| What you see | What to do |
|---|---|
| "Claude is not connected" or "ChopScene has stopped" | Open Claude Code in the same folder and say "continue chopping". Finished work is kept. |
| `/chopscene` is not in the list | Start a new Claude Code session. After the install with two commands, use `/chopscene:chopscene`. |
| Python is missing or too old | Install [Python](https://www.python.org/downloads/) 3.12 or newer and tick **Add python.exe to PATH**. Then open Claude Code again. |
| Claude finds no moments | Choose another clip length, or tell Claude in the note what the video is about. |
| The video has no sound | ChopScene chooses by what is said, so it needs a video with speech. |
| It is slow | Choose a smaller transcription model and **Standard** video quality. The first video also takes longer, because the speech model is downloaded. |
</details>

<a id="for-developers"></a>
<h3><img src="docs/images/title-for-developers.svg" width="100%" alt="For developers"></h3>

<details>
<summary><b>How it is built</b></summary>

```
skills/chopscene/
  SKILL.md               what Claude does
  scripts/chopscene.py   the commands Claude uses (setup, start, wait, answer, ...)
  app/                   the local server: desk.py (questions for Claude), brain.py (what is asked and how answers are
                         read), jobs.py (the workflow), render.py (the six designs), transcribe.py, tracking.py, ...
  web/                   the page
```
</details>

<a id="install"></a>
<h3><img src="docs/images/title-install.svg" width="100%" alt="Install"></h3>

<img src="docs/images/install.svg" width="100%" alt="Installing the ChopScene skill with two commands">

First get [Python](https://www.python.org/downloads/) 3.12 or newer and tick **Add python.exe to PATH**. Then choose one way.

**Two commands** in Claude Code, one after the other:

```
/plugin marketplace add nawaid-zaman/ChopScene-skills
```

```
/plugin install chopscene@chopscene-skills
```

**Or let Claude do it.** Paste this into Claude Code:

```
Install this skill for me: https://github.com/nawaid-zaman/ChopScene-skills
```

**Or by hand.** On this page click **Code**, then **Download ZIP**. Unpack it and double-click `install.bat`.

The first time you use it, ChopScene tells you which packages are missing (and ffmpeg, if you do not have it) and asks before it installs them.

Next: **[the walkthrough](docs/walkthrough.md)**.

<details>
<summary><b>Update or remove</b></summary>

- **Update:** ask Claude to update the skill, use `/plugin marketplace update chopscene-skills`, or download it again and run `install.bat`.
- **Remove:** `/plugin uninstall chopscene@chopscene-skills`, or delete the folder `.claude\skills\chopscene` in your user folder. To free the space of its packages too, delete the folder `.chopscene` in your user folder. Your clips are not touched.
</details>

<a id="licence-and-credits"></a>
<h3><img src="docs/images/title-licence-and-credits.svg" width="100%" alt="Licence and credits"></h3>

ChopScene is free to use, change and share under the [MIT licence](LICENSE). Please keep the copyright line when you share it.

ChopScene is built on [Whisper](https://github.com/openai/whisper), [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [ffmpeg](https://ffmpeg.org), [yt-dlp](https://github.com/yt-dlp/yt-dlp), [OpenCV](https://github.com/opencv/opencv) and [MediaPipe](https://github.com/google-ai-edge/mediapipe). The optional upscaler is [Upscayl](https://github.com/upscayl/upscayl-ncnn) (AGPL-3.0). It is downloaded only if you ask for it.

The two small face models in [`skills/chopscene/models`](skills/chopscene/models) come from others and keep their own licences: YuNet (MIT) and MediaPipe Face Landmarker (Apache 2.0).
