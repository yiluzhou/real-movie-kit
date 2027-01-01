# Several computers draw one film

For the old computer in the next room, or two or three of them: no farm software, no shared drive needed, nothing installed there but Blender and an SSH server. For ten machines or more, or several people, take [Flamenco](https://flamenco.blender.org) (GPL, by Blender Studio; read, not tested).

1 is it worth it - 2 setting a computer up - 3 describing it here - 4 sharing a film - 5 why pictures of two cards differ - 6 cards that cannot clean noise - 7 network and disks - 8 what goes wrong - 9 what is tested

## 1. Is it worth it?

Add up the points of the cards ([engines-and-time.md](engines-and-time.md), section 8). One GTX 1080 Ti is 15 % of an RTX 3090, three are 46 %. Then take away: cleaning on a processor if the card cannot, loading the scene, the network. Measured in 4K: a Titan V drew a picture in 21 s where an RTX 3090 finished one every 5.75 s, so it added a quarter to a third. A computer with two GTX 1080 Ti finished a furry picture every 50 s, the 3090 every 10 s; with the cleaning taken off its processor (section 6) it was more than twice as fast.

Processors and memory of the other computers help too: cleaning, checks, encoding.

## 2. Setting a computer up

These steps change settings of that computer. **Its owner does them, or says yes to each.** An agent never types a password and never stores one.

**Windows 10 or 11** (PowerShell as administrator, on that computer):

```powershell
Add-WindowsCapability -Online -Name 'OpenSSH.Server~~~~0.0.1.0'                       # the SSH server of Windows
# let in only this one computer, by cable and by Wi-Fi if it has both addresses; do it before the server starts
Set-NetFirewallRule -Name 'OpenSSH-Server-In-TCP' -Enabled True -Profile Any -RemoteAddress 192.0.2.5,192.0.2.6
Set-Service sshd -StartupType Automatic; Start-Service sshd
powercfg /change standby-timeout-ac 0                                                 # it must not fall asleep; the screen may
```

If the firewall rule does not exist yet, `New-NetFirewallRule -Name 'OpenSSH-Server-In-TCP' -DisplayName 'OpenSSH Server' -Direction Inbound -Protocol TCP -LocalPort 22 -Action Allow -RemoteAddress ...`.

The key: on your computer `ssh-keygen -t ed25519` (if there is none), then the line of the **.pub** file goes, on that computer, into
- `C:\ProgramData\ssh\administrators_authorized_keys` if its user is an administrator. This file must belong to administrators only, otherwise the server ignores it without a word: `icacls FILE /inheritance:r /grant '*S-1-5-32-544:F' /grant '*S-1-5-18:F'`;
- `C:\Users\NAME\.ssh\authorized_keys` if not.

Write it as ASCII or UTF-8 without BOM, one line for each key. When the key works, switch passwords off: `PasswordAuthentication no` and `KbdInteractiveAuthentication no` at the very top of `C:\ProgramData\ssh\sshd_config` (keep a copy), test with `sshd.exe -t`, then `Restart-Service sshd`.

**Linux:** `sudo apt install openssh-server`, the key with `ssh-copy-id NAME@ADDRESS`, the same two lines in `/etc/ssh/sshd_config`. **macOS:** System Settings, General, Sharing, Remote Login, only for your user.

Then, once, from your computer: `ssh NAME@ADDRESS` and compare the fingerprint it shows with the one of the server (`ssh-keygen -lf` on its `ssh_host_ed25519_key.pub`) before you say yes. The user does that; it is the moment that decides whom you trust.

**To undo all of it:** stop and disable `sshd`, take the key line away, put the copy of `sshd_config` back, remove the firewall rule, set the sleep time again. `farm tidy NAME --out` removes what the farm wrote; the rest is one folder.

## 3. Describing it here

```bash
python "$KIT/kit.py" run farm add attic --address 192.0.2.10 --user me --system windows --folder C:/movie-farm --cards 0,1 --cannot-clean
python "$KIT/kit.py" run farm prepare attic --send-blender          # makes the folder, brings Blender (900 MB) and the tools, compares the versions
python "$KIT/kit.py" run farm                                       # all computers at a glance: cards, memory, heat, jobs
python "$KIT/kit.py" run farm run attic test --wait 60 -- {blender} --version
```

- **The same version of Blender everywhere**, to the last digit. `--send-blender` copies the portable one of this computer when the systems are the same; otherwise fetch the same version there and give its path with `--blender`.
- The folder must have no blanks in its name.
- **Windows: somebody has to be signed in there** (the screen may be locked). A login with a key has no password for network drives and its programs die with the connection, so jobs run as a scheduled task in the session of that user.
- `"spare"`: a second address of the same computer, tried when the first does not answer (cable and Wi-Fi). A firewall rule that names only one address of your computer shuts you out as soon as you change from Wi-Fi to cable.
- The settings stay in `settings.local.json`, which is never published.

## 4. Sharing a film

```bash
python "$KIT/kit.py" run farm_share SCENE.blend OUT_FOLDER --on here:0,attic --samples 128 --size 3840x2160
python "$KIT/kit.py" run farm_share build.py OUT_FOLDER --on here:0,attic --light 26,250,0,0,1.2,9          # as pure light
python "$KIT/kit.py" run render_film --look OUT_FOLDER
```

It opens the scene once here, finds all files it needs, sends what is new, lets every computer draw the same three pictures (the exam), then hands out batches of about ten minutes, every sixth picture of the film first. Each picture that comes back is compared with its neighbours before it enters the film. Files `pause` and `stop` in the folder work as in `render_film`; the same command goes on.

Not possible: scenes that are moved by code of their own (frame handlers). They cannot be kept in a .blend; draw them here.

What experience has put into it:

- **Small batches, not halves.** A film cut into fixed halves waits for the slower computer. Batches of ten minutes cost little starting time and nobody waits.
- **From the other computers only through a check.** A picture arrives under another name, is read completely, compared, and only then gets its name; what exists is never overwritten.
- **A missing file draws a wrong picture without an error.** In the very first test a cord and all surfaces were missing. `farm_remap` turns the paths of the scene and ends the program if one is missing. It cannot know files that a script reads while the scene moves (voice timings, tables): then there is no error, only another moment of the film. Name them with `--also`. The exam finds the rest.
- **Ask a program to end, do not kill it.** See [long-render-rules.md](long-render-rules.md), section 5.

## 5. Why pictures of two cards differ

The same scene, samples and noise pattern; 4K, steps of 255, largest soft difference = after averaging blocks of 32 pixels:

| scene | mean | largest soft difference | |
|---|---|---|---|
| a joint under the microscope, 16 samples | 0.07 | 0.35 | nobody can see it |
| laboratory table, up to 64 samples | 0.23 | 0.18 | noise only |
| furry figures, 12 samples | | 1.5 | looks the same |
| a room with glass | | **3 to 5 at one glass edge, in every picture** | not for sharing: mixed, the edge shimmers |

Cards of different makes round differently, and ray tracing hardware finds thin edges a little differently (our explanation, not proven). Noise does not matter, it differs from picture to picture anyway. **A steady difference in one place does**, because alternating pictures make it flicker. So: the exam, and if it is failed, whole shots for each computer (`--shots 1-120,121-300`): at a cut nobody can compare.

Different versions of Blender, of the noise filter, or cleaning once on a card and once in another way differ everywhere. One way for a whole shot.

## 6. Cards that cannot clean noise

Blender's noise filter needs an NVIDIA card of 2017 or newer. GTX 10 cards draw well, but then their processor cleans: 115 s for a 4K picture instead of 23 to 47 s. `--cannot-clean` in the settings (`"cleans": false`): that computer saves raw layers (`farm_raw_layers`, about 60 MB a picture in 4K), your computer cleans them (`farm_clean`, 1 to 2 s on a card). It more than doubled their speed. The result is Blender's own, to 0.06 of 255.

One cleaner for everything: each takes 1.5 to 2 GB of the card, and one for every scene filled it.

## 7. Network and disks

- Measured: gigabit cable 60 MB/s (110 at best), Wi-Fi 2 to 7, a radio link between two routers 35 to 60. A 4K picture is 10 to 25 MB, raw layers 60: with five cards at work the radio link was the brake, not the cards. Cable where it can be, and the smallest files that do.
- Big files that are read again and again (scenes, textures, mesh caches) belong on the disk of the computer that reads them. A mesh cache read from a network drive picture by picture was five times slower.
- To spare an SSD, or if all see one network drive: `"out": "Z:/farm/attic"` as jobs there see it and `"out_here": "//server/share/farm/attic"` as this computer sees it. Then nothing has to be fetched. Blender takes a path that begins with `//` as "beside the scene file": give jobs the drive letter.

## 8. What goes wrong

| sign | cause | cure |
|---|---|---|
| `does not answer` | asleep, other address, firewall names only one address of yours | wake it, `--spare`, both addresses in the rule |
| `Permission denied (publickey)` | key in the wrong file, wrong owner of the file, BOM | section 2 |
| the job is `lost` at once (Windows) | nobody is signed in there | sign in, lock the screen |
| a job does not see drive Z: | it was started by plain SSH | `farm run` starts it in the user's session |
| an exam with 20 of 255 everywhere | another Blender version or colour setting, a texture missing | `farm prepare`, look at OUT_FOLDER/exam |
| the cards there are numbered differently | CUDA sorts by speed, nvidia-smi by slot | the tools set `CUDA_DEVICE_ORDER=PCI_BUS_ID` |
| two Blenders on one old card stand still, card at 0 % | happened once for 12 minutes | one drawing program a card; cleaning beside it is fine |
| PowerShell breaks a long command | quotation marks | the tools send it as a file |

## 9. What is tested

`python kit.py test test_farm test_farm_clean`: on one computer with a made-up second one (a folder that only gets what is sent to it): sending, jobs, sharing with a stop in the middle, a spoiled picture, a failed exam, cleaning afterwards, missing files. **Not tested in this general form: SSH itself, the scheduled tasks of Windows, Linux and macOS as other computers, several cards.** An older version, written for one home, drew thousands of pictures in 4K for two films on three Windows computers with six cards; the numbers on this page come from there.
