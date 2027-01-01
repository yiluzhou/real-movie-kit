# Models and their licences

Looked up on the makers' pages on **1 January 2027**. Models and licences change every few weeks: open the page again before you fetch or publish anything, and write the date into the plan of the film. Nothing here was run by us. "Card" = graphics memory.

## Open models: they run on your own computer

| model | what it does | size on disk, card, time (the makers' numbers) | licence of the weights in plain words | films that earn money? |
|---|---|---|---|---|
| **[LTX-2.5](https://github.com/Lightricks/LTX-2)** (Lightricks; 1.6.3, 24 November 2026) | text, pictures at any moment, or a whole guiding video to video **with sound**; 1024 x 1536 at 24 a second by default, up to 3840 x 2176 in tiles; takes and writes EXR light | basic set 66 GB; fp8 and offloading for small cards | **LTX-2.x Community License** (August 2026): free for everybody whose yearly income is below 10 million dollars. Your results are yours. You must **say clearly that the material was made by a machine**, must not remove marks, not imitate persons without their consent, not build a competing product. Hugging Face asks for an account and an "agree" | yes, below that income |
| its add-ons: [Layout-To-Render](https://huggingface.co/Lightricks/LTX-2.5-22b-IC-LoRA-Layout-To-Render) (LTX-2.5), [Union Control](https://huggingface.co/Lightricks/LTX-2.3-22b-IC-LoRA-Union-Control) (LTX-2.3: depth, edges, pose), Clean Plate, Relight (2.3), SDR to HDR, Refine Details, Slow Motion | a 3D layout becomes a filmed-looking shot; something is removed; new light | 0.3 to 1.3 GB each, always for ONE base version | the same licence as their base; "agree" on the page | as above |
| **[Wan2.2](https://github.com/Wan-Video/Wan2.2)** (Alibaba) | TI2V-5B: text or first picture to 1280 x 704, 24 a second. A14B: 480p and 720p | 5B: 34 GB of files, 24 GB card. A14B: 126 GB, 80 GB card as published, less with offloading in other programs | **Apache 2.0**, no claim on results. Newer Wan models were not published openly | yes |
| **[Wan2.2-Fun](https://github.com/aigc-apps/VideoX-Fun)** (alibaba-pai) | steered by depth, pose, edges or straight lines; by a camera path; by first and last picture | Control A14B 69 GB, 5B 24 GB; widths of 512, 768, 1024; 81 pictures at 16 a second | **Apache 2.0**, code and weights | yes |
| [VACE](https://github.com/ali-vilab/VACE) (Wan2.1) | changes part of a clip inside a mask, continues it, follows a guide | 1.3B 19 GB, 14B 75 GB | Apache 2.0 | yes |
| **[Kandinsky 6.0](https://github.com/kandinskylab/kandinsky-6)** (October 2026) | 5 s with 44 kHz sound and lips; text, first picture, first and last picture, sound or video as a guide; 480 x 864, then its own enlarger to 1920 x 1080 | Lite 27 GB, Pro 81 GB; on an RTX 4090 in Full HD: Lite distilled 209 s, Pro distilled 381 s, Pro 1097 s; 16 GB cards work | **MIT**, code and weights | yes |
| [Cosmos 3](https://github.com/NVIDIA/cosmos) (NVIDIA) | models of the physical world for robots; a variant follows depth, edges or segments | Nano 35 GB; its makers name RTX Pro 6000 and H100 | OpenMDW 1.1, free | yes |
| [ReCamMaster](https://github.com/KlingAIResearch/ReCamMaster) | draws a clip again from a new camera path | 3 GB plus Wan2.1 1.3B | MIT; its weights Apache 2.0. The good version is not open | yes |
| [HunyuanVideo 1.5](https://github.com/Tencent-Hunyuan/HunyuanVideo-1.5) (Tencent) | a light model people will recommend | 33 GB | **Tencent's community licence does not hold in the EU, the UK and South Korea** and forbids to show results there: out for anything on YouTube | no |

**Which files?** "bf16" is the full version, "fp8" and "int8" the small ones, "distilled" needs 8 to 12 steps instead of 40 to 50. Begin with the distilled fp8 version. On Windows some speed-ups are missing (LTX says so itself); it works without them.

**One program for all:** [ComfyUI](https://github.com/Comfy-Org/ComfyUI) (GPL-3.0; the portable version needs no installation). A workflow is a .json file; a running ComfyUI takes it over its local address (`/prompt`), so an agent can change the text, the seed and the guide file and start it without a window. Nodes of strangers run code on your computer: only the built-in ones and those of the model's makers.

## What the licence words mean for a film

| it says | for you |
|---|---|
| MIT, Apache 2.0, OpenMDW | use it, also for money; nothing has to be named in the film, the notice stays with the program |
| CC BY | name the maker in the description |
| non-commercial, CC BY-NC, "research only" | not for a film that earns money; "research only" not for a film at all |
| community licence | read it: income, countries, duty to say that it is generated, no competing models |
| gated, "agree to access" | the user makes the account, reads and agrees; an agent does not click it away |
| code MIT, nothing about weights | the weights are the thing you use: no licence = do not use |

The licence of the model says nothing about **what is in the picture**: brands, buildings, works of art, a face that resembles somebody. That remains your duty.

## Hosted services

For films that may cost money or when no card is there. They change too fast for a table; ask these questions and write the answers down with the date:

- **Real size** of what is drawn, not of the enlarged file (many draw 720p and sell "4K").
- Length of a clip, pictures a second, price of a try, what a refused try costs.
- Who owns the result, may it be shown for money, may the service train on your pictures?
- Does it accept a first and a last picture, a guide video, reference pictures of a person, and how many?
- Which mark does it put in (SynthID and others)? It stays in.
- Is there a way in for programs (API), and may an agent use it under the terms? Key and payment stay with the user.

Seen in December 2026 on Google's pages (read, not tried): Flow with Gemini Omni Flash made 3 to 15 s in 360p or 720p, everything above is enlarged; up to six reference pictures, first and last picture.
