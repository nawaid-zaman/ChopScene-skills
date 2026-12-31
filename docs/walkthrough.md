# ChopScene skill, step by step

From a long video to finished clips, with Claude. Each step shows what you see on the screen.

[1. Start](#1-start-it) · [2. Add a video](#2-add-a-video) · [3. Design and options](#3-choose-a-design-and-options) · [4. Chop](#4-click-chop) · [5. Approve](#5-approve-the-moments) · [6. Look](#6-look-at-your-clips) · [7. Edit](#7-edit-a-clip) · [8. Post](#8-post-it) · [In the chat](#working-in-the-chat) · [Settings](#settings) · [Tips](#tips-for-better-clips) · [Problems](#if-something-goes-wrong)

## 1. Start it

Open Claude Code in the folder where you want your clips. Type `/chopscene`, or simply say "chop this video". After the install with two commands, the name is `/chopscene:chopscene`.

The first time, Claude checks what is missing on your computer and asks before it installs anything. Then it offers to open the ChopScene page. Say yes for the page, or no to work [in the chat](#working-in-the-chat).

> Nothing installed yet? See [Install](../README.md#install) first.

![The ChopScene start page](images/step-start.webp)

At the bottom left you see whether **Claude is connected**. Keep Claude Code open while a video is being made.

## 2. Add a video

Drop a video on the page, or click the box to choose one. You can also paste a YouTube link, click **Fetch** and pick the quality. Choose 1080p when you can, above all for the designs **Creator Pop** and **Full Bleed**, which zoom in on the speaker.

The video needs speech, because Claude chooses by what is said. Only use videos you have the right to use.

![A video has been added](images/step-video.webp)

## 3. Choose a design and options

The designs are in groups. **Featured** comes first, with nine that work for almost every video. The other groups hold the rest, 79 designs in all. A star puts a design into your own group **Favourites**.

![The designs, with the group Featured open](images/step-designs.webp)

Designs marked "Takes longer" cut the speaker out of every picture, so they need several times as long. You can change the design later, for one clip or for all of them.

![The options for a new video](images/step-options.webp)

| Option | Choices |
|---|---|
| **Video** | MP4, MOV, MKV, AVI, WEBM or M4V, or a YouTube link with a choice of quality |
| **Clip length** | Short (20 to 60 s), Standard (30 to 120 s), Long (1 to 3 min), Story (1 to 5 min) |
| **What kind of video is it?** | Podcast, lecture, tutorial, story, panel or speech, and a note for Claude. Both help it choose better. |
| **Transcription quality** | Tiny, Base, Small (default), Medium, Large. Bigger is more accurate but slower. |
| **Language** | English, or Auto-detect for other languages |
| **Video quality** | **Better** is sharper. **Standard** is faster and makes smaller files. |
| **Finishing** | Captions, title, follow the speaker, a trailing video at the end, and a test run |

**First time?** Switch on **Test run**. It uses only the first 5 minutes and makes one clip.

## 4. Click Chop

ChopScene shows how long it will take on your computer. Click **Chop**.

![The page while ChopScene is working](images/step-working.webp)

Your computer listens to the video and writes down every word. Then Claude reads it and picks the best moments.

## 5. Approve the moments

No clip is made before you say so.

![Three moments waiting for approval](images/step-approve.webp)

- Click a picture to play the moment.
- Untick what you do not want.
- Change a title, a start or an end.
- Not happy? Type what you are looking for, for example "funnier moments", and click **Find others**. The ones you ticked stay.

Then click the yellow button, for example **Make 2 clips**.

## 6. Look at your clips

Claude looks at the finished clips and corrects a bad one once. Then you can play them on the page.

![Finished clips](images/step-clips.webp)

**Open folder** shows the files. **Design for all** changes the look of all clips at once, and **Add a clip** makes one from any part of the video that you choose yourself.

## 7. Edit a clip

Click **Edit** under a clip.

![The Edit panel](images/step-edit.webp)

| Part | What you can do |
|---|---|
| **Title** | Change it, let Claude write a new one, or hide it |
| **Captions** | Switch them off, or click **Re-subtitle** to write them again with a more accurate model |
| **Trim** | Move the start or the end |
| **Design** | Give this clip another look. The pictures show your own clip in each design. |
| **Framing** | **Follow the speaker**, **Centre**, **Whole picture** for slides, or **Custom** to move the picture yourself |
| **AI upscale** | Sharper edges for blocky videos in 360p or 480p. Optional: download it once in Settings. It needs 4 GB of free memory. |

Click **Apply & re-render** to make the clip again.

## 8. Post it

Scroll down in the Edit panel. Click **Write post text** and Claude gives you a caption and hashtags. Change them as you like, click **Copy** and paste them next to your video.

Under **Download** you get the finished clip, the raw cut without a design, or the subtitles as a file for YouTube and video editors.

<img src="images/step-post.webp" alt="Post text and downloads in the Edit panel" width="480">

Finished? Click **I'm done**. ChopScene stops, and Claude tells you where your clips are.

## Working in the chat

You do not need the page. Just talk to Claude:

- "Chop this video: C:\Videos\podcast.mp4", or a YouTube link instead of the file
- "Use the Cinema design and make short clips"
- "Keep 1 and 3, and find something funnier"
- "Don't ask me before making clips"
- "Write the post text for clip 2"
- "Give me the subtitles of clip 1 as a file"
- "Continue chopping", "Restart ChopScene"

## Settings

Click **Settings** at the bottom left.

| Setting | What it does |
|---|---|
| **Ask me before making clips** | On. Switch it off and Claude's choice goes straight through. |
| **Check the finished clips** | On. Claude looks at every clip and corrects a bad one once. It uses a little more of your Claude plan. |
| **Logo** | Appears in the **Signature** design |
| **Trailing video** | Plays after the end of a clip, only when you switch it on |
| **More** | Speed, speech recognition, face detector and the optional AI upscaler |

<img src="images/step-settings.webp" alt="The settings" width="480">

## Tips for better clips

- **Tell Claude what the video is about.** One sentence in the note is enough.
- **Try another clip length** if the clips feel cut off or too long.
- **Use a good source.** 1080p gives sharper clips than 360p.
- **Names spelled wrong in the captions?** Click **Re-subtitle** and choose a bigger model.
- **A slide is cut off?** ChopScene shows slides and pictures whole when nobody is in them. If one is missed, for example because it has a photo of a person, open **Framing**, choose **Custom**, go to that moment and click **Whole picture from here**.
- **Wrong person in the picture?** Open **Framing**, choose **Custom** and drag the window to the right place.

## If something goes wrong

| What you see | What to do |
|---|---|
| "Claude is not connected" or "ChopScene has stopped" | Open Claude Code in the same folder and say "continue chopping". Finished work is kept. |
| `/chopscene` is not in the list | Start a new Claude Code session. After the install with two commands, use `/chopscene:chopscene`. |
| "ChopScene needs Python 3.14", or Python is missing | Run `winget install Python.Python.3.14` in a terminal, then open Claude Code again. A newer Python can stay installed: ChopScene finds the right one. |
| Claude finds no moments | Choose another clip length, or tell Claude in the note what the video is about. |
| The video has no sound | ChopScene chooses by what is said, so it needs a video with speech. |
| It is slow | Choose a smaller transcription model and **Standard** video quality. The first video also takes longer, because the speech model is downloaded. |

[Back to the main page](../README.md)
