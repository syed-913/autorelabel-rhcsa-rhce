# Changelog

Changes to the program, newest first. Planned versions are in [ROADMAP.md](ROADMAP.md).

Versions follow [semantic versioning](https://semver.org): a patch release (1.0.1) only fixes things, a minor release (1.1.0) adds something without breaking what you use, and a major release (2.0.0) may change how things work. The website and documentation aren't versioned. Check yours with `./autorelabel --version`.

## 1.6.2 (2026-12-03)

### Fixed

- **The practice list lagged behind the keyboard.** Every arrow key read all the task files again to show the line under the list, which took a quarter of a second, so holding an arrow key left the cursor seconds behind, and space waited behind it. The list now works those lines out once when it opens, and the cursor keeps up.

## 1.6.1 (2026-12-01)

### Fixed

- **An exam left behind kept its clock running.** Destroying the lab didn't end an exam that had started on it, so hours later its warnings (30, 10, 5 and 1 minutes left, then time is up) still reached your desktop, with the lab and autorelabel long gone. Destroying a lab, from **Lab and box**, `./autorelabel lab destroy` or when the other exam's lab takes its place, now ends the exam or practice that needed it. Graded sessions keep their results. An exam whose lab is gone also stops its clock by itself, and the exam screen goes back home when that happens.
- **`clear` failed on the nodes from Ghostty.** SSH passes your terminal's type to the node, and RHEL 10 doesn't know newer ones such as Ghostty's `xterm-ghostty` or kitty's `xterm-kitty`, so `clear` stopped with "unknown terminal type". SSH from autorelabel's whole window and `./autorelabel ssh` now report `xterm-256color` for a terminal RHEL 10 doesn't know. The work view and the Exam Desk already did.

## 1.6.0 (2026-12-01)

### Added

- **The task beside your terminal, in the text interface.** `s` and `c` on the exam screen now open the node's SSH session or console inside autorelabel, with the selected task beside it, so its addresses and names stay in sight while you type. `Ctrl+]` goes back to the task list to mark the task or pick another node; the terminal keeps running, and `s` or `c` brings it back where you left it. `Alt+←` and `Alt+→` show the other tasks, and `Shift+PageUp` scrolls back through the output. `vim`, `less`, Tab completion and `Ctrl+C` work as in any terminal. The node actions menu (`n`) still opens SSH and the console in the whole window.
- **Your own root password.** Set it in Settings, or with `./autorelabel config root_password=...`, and every node's root account gets it when an exam or practice starts, so you never have to look it up. Left empty, each session gets a random one, as before. In an RHCSA exam you still reset node2's, to the password its task gives.
- **The practice list shows which tasks hold up others.** Tasks are grouped under their objective domains, and ⚑ marks the ones that start with a node that doesn't boot, a root password to reset, a node off the lab network or no repositories. The line under the list gives the reason. Every task without ⚑ stands on its own.
- **The Exam Desk splits both ways.** Split ⇅ puts two terminals one above the other, each the full width; Split ⇆ still puts them side by side.

### Changed

- autorelabel's private Python environment also gets [pyte](https://github.com/selectel/pyte), the terminal emulator behind the new terminal. The launcher installs it on its own, pinned and checked like the other packages.

## 1.5.3 (2026-12-01)

### Fixed

- **A task left node2 unreachable without saying so.** *Bring the network up automatically at boot* starts with node2's lab connection down, so SSH to node2 failed with "No route to host", also while you worked on node2's other tasks. Its prompt only spoke of "after every reboot". It now says that node2 starts unreachable, and it is marked as a console task, like *Configure node1's network*, with the console and how to log in under it.
- **The task list can be worked from the top.** The tasks that hold up a node now come first, each after the ones it needs: a node that doesn't boot, node2's unknown root password, a node that isn't on the lab network. The repositories task, which covers node1 and node2, came before the reset of node2's root password, which you need to log in to node2 at all; it now comes after it. A practice session lists its tasks in the same order.

## 1.5.2 (2026-12-01)

### Fixed

- **The Exam Desk didn't show the exam instructions.** A node's root password appeared only in the header of an open console, and RHCE's `student` password nowhere. The desk now has an **Instructions** button with the same instructions as the text interface: the nodes with their addresses and root passwords, the network, the RHCE accounts and the rules. The line under the node tabs gives the selected node's address and passwords.

## 1.5.1 (2026-11-28)

### Fixed

- **Growing a file system to exactly the size asked could lose a check.** `df` leaves out the space a file system keeps for itself, so two RHCSA tasks read a correct answer as too small:
  - *Extend a logical volume and its XFS file system*: XFS keeps a 64 MiB log inside the file system, so a logical volume grown to exactly the lower bound shows 64 MiB less in `df`. The check now allows for the log.
  - *Extend a logical volume with an ext4 file system*: an ext4 grown to exactly 700 MiB shows about 646 MiB in `df` (its journal and inode tables). The check now reads the size the file system records, from `tune2fs -l`.
- **A retake could start from the wrong place.** The lab keeps one exam starting point: the last session prepared on it. After a practice, or a session of the other exam, a retake went back to that session's starting point, with tasks that weren't the exam's, and with the lab rebuilt or removed it failed. A retake now checks that the starting point is its exam's, and prepares it again when it isn't.
- **Enter didn't start a practice.** In the list of practice tasks, Enter undid the tick Space had made. Enter now starts the practice with the ticked tasks, or, with none ticked, with the highlighted one.
- **A long command on a serial console ran over the prompt.** A serial console can't tell the node how wide the window showing it is, so the shell assumed 80 columns and drew the rest of a longer line over the start of the prompt. A login on the console now asks the terminal for its size, and the Exam Desk sets it again whenever a console's tile changes size, so the shell and full-screen programs like `vim` redraw to fit.
- **In the Exam Desk's split view, a console could be wider than its tile**, with its right edge cut off, after it had been shown at full width. A tile's terminal now always fits the tile.
- **No more login banner on the lab nodes.** Every login showed a note about `mgmt0` and the `vagrant` account. The exam's instructions already give those rules, and the real exam shows no such banner.

## 1.5.0 (2026-11-22)

### Changed

- **autorelabel no longer needs Vagrant.** HashiCorp ends Vagrant at the end of 2026, so autorelabel now makes the lab VMs itself, with exactly the same virtual hardware: the same disks and network cards, with the same names inside the VMs, so every task works as before. The box is kept as autorelabel's own files in your lab storage folder (`boxes/`). Installing is shorter: no Vagrant, and no `vagrant-libvirt` plugin, which needed a compiler and Ruby's development files.
- **Your box and your lab carry over.** A box built by an earlier version is converted once, the first time a lab needs it, so you don't build it again; then Vagrant's copy is removed. A lab Vagrant made keeps working, and so does an exam on it: autorelabel reaches its VMs with the keys Vagrant left. Vagrant can stay installed for your own projects, or go if nothing else of yours uses it.
- **Keys of your own.** Each box build makes an SSH key on your computer, and each lab swaps a key of its own into every VM on first boot. No box trusts Vagrant's well-known key any more.
- **VirtualBox labs take far less disk.** Each lab VM is a linked clone of the box: it starts as a few kilobytes on top of it, where Vagrant copied the box's 1.4 GB disk into every VM (about 7 GB for an RHCE lab).

### Fixed

- **Old box images piled up in libvirt's storage pool.** `vagrant-libvirt` copied the box into the pool and never removed it, about 600 MB for each box you built. autorelabel now removes the images no lab uses, including those.
- `./autorelabel uninstall --keep-box` keeps the box, now that it lives in the lab storage folder.
- **The host check no longer stops you while a VirtualBox lab runs.** It took the lab's own network, which exists only while lab VMs use it, for another network on the lab's addresses, and called it a problem to fix.
- The uninstaller now removes the storage pool's disks one by one (it asked libvirt for a list with an option libvirt doesn't have, and relied on removing the folder).

## 1.4.2 (2026-11-21)

### Fixed

- **`./autorelabel uninstall` could delete autorelabel's own launcher.** It removes the `autorelabel` folder inside your lab storage directory. With the storage directory set to the autorelabel folder itself, that path is the launcher, and it was deleted. The uninstaller now removes real folders only, never a file, a link or the autorelabel folder.
- **The lab storage directory is checked everywhere you set it.** The setup and Settings refuse the autorelabel folder, anything inside it, and a path that isn't a full path. Before, Settings saved any value, and a relative one followed whatever folder autorelabel was started from.
- **Settings no longer moves the lab storage out from under your box and lab.** Moving it used to leave libvirt's storage pool at the old place, and the next lab stopped with "pool already exists". Settings now says how to move it.

### Changed

- Tested on Ubuntu 26.04 LTS with its Python 3.14, and CI now runs the unit tests on Python 3.12 and 3.14. After a system upgrade that changes Python, `./autorelabel` sets up its Python environment again by itself.

## 1.4.1 (2026-11-14)

### Changed

- Exam Desk: **Open VS Code** opens only this computer's tunnel to the RHCE control node. The page builds the address from fixed parts and a port number, whatever it receives.

## 1.4.0 (2026-11-14)

### Added

- **The Exam Desk: the exam in your browser.** Press `w` on the exam screen, or run `./autorelabel desk`. It shows:
  - the tasks on the left, with done and review marks;
  - a terminal or the serial console to every node on the right, one or two side by side;
  - the clock on top, with warnings at 15 and 5 minutes, and reset node and end exam, each with a confirmation.

  Your shells survive a closed or reloaded tab. At time up the terminals become read-only, and that is enforced by autorelabel, not by the page. Full screen hands Ctrl+W, Ctrl+T and Ctrl+N to your shell in Chrome, Chromium and Edge. The text interface keeps working beside it.
- It is reachable only from your own computer, by your own user, and only from its own page. It opens after you type a code that autorelabel shows you, and it keeps no cookie. The [security guide](https://autorelabel.dpdns.org/docs/security/) has the details.

### Fixed

- With `AUTORELABEL_WORKSPACE` set (a second, separate setup), the proctor now finds its exam. Before, it exited at once and the clock stopped counting.

## 1.3.1 (2026-11-14)

### Changed

- **Installing takes less typing.** If Python's `venv` module is missing, `./autorelabel` now offers to install it with the one command for your distribution, and carries on. Together with **Fix for me** on the host check, which installs Vagrant, Packer and libvirt for you, you only need `git` and three commands to start.
- The results dashboard's exam filter is now matched against a fixed list in a way code scanning can follow. It was already limited to RHCSA and RHCE.

### Fixed

- **Fix for me** no longer starts the VirtualBox step where VirtualBox comes from Oracle's download page (Debian, Ubuntu, Fedora and RHEL families). It used to add you to the `vboxusers` group, which fails until VirtualBox is installed, and stop there. The step is now listed for you, with the download page.

## 1.3.0 (2026-11-13)

### Added

- **The results dashboard: your graded attempts in the browser.** Start it with `./autorelabel dashboard`, or press **o** on **Progress and history** in the text interface. It shows:
  - your scores over time against the pass mark: point at a result for its details, select it for its report;
  - the objectives that keep costing you points;
  - the checks you failed more than once;
  - the answers that worked before the grading reboot and not after it;
  - every objective of the exam, tested or not, with your share of its points and its trend;
  - every task you have met, with each of its checks;
  - each attempt's full report, every check before and after the reboot.

  You can count full exams only, or practice sets as well. It reads the files autorelabel already keeps and changes nothing.
- It runs on your computer only, at `127.0.0.1`, and loads nothing from the internet. The address it opens works once and only for your own user, it answers to no other host name, and its pages hold no script. The [security guide](https://autorelabel.dpdns.org/docs/security/) has the details.

### Fixed

- **Progress and history** in the text interface no longer stops at a damaged line in your attempt history.

## 1.2.0 (2026-11-13)

### Changed

- **Generated exams vary more.** Every exam still has 20 tasks worth 300 points and the same pass mark. What changed:
  - It now has one of three difficulty mixes: 6, 5 or 4 hard tasks, with medium tasks making up the rest.
  - The objective domains have wider ranges.
  - The generator plans ahead, so a task is no longer crowded out by the others.

  Before, 8 RHCSA tasks and 4 RHCE tasks came up in fewer than 3 exams in 100, some of them almost never. Now even the rarest task comes up in about 4 RHCSA exams in 100, or about 7 RHCE exams in 100.
- **Your last two exams are held back.** A task from your previous graded exam is much less likely to come up in the next one, and a task from the exam before that somewhat less. Measured over many exams in a row, an RHCSA exam now repeats about 2 of the previous exam's 17 drawn tasks, where it used to repeat 5. Practice sets don't count. Attempts graded before 1.1.1 don't record their tasks, so this starts with your first exam graded on 1.1.1 or later.
- A damaged line in your attempt history no longer stops a new exam from starting.
- The same seed gives a different exam than in 1.1, and it also depends on your last two exams. **Retake** still repeats an exam exactly.

### For contributors

- A blueprint may list `alternative_mixes`, and `bank lint` checks that every mix has the blueprint's task count and points.

## 1.1.1 (2026-11-13)

### Security

- **VirtualBox: the lab VMs could reach services that listen only on your computer's `127.0.0.1`.** The box build needs a VirtualBox NAT option for the installer, the finished box kept it, and every lab VM inherited it. So a program inside a VM could connect to `10.0.2.2` and reach, for example, a local database or development server. The option is now turned off in the box, in the lab, and before every VM start, which also covers labs built with 1.1.0: you don't need to rebuild anything. If VirtualBox refuses these settings for a VM, the VM isn't started, and you see what VirtualBox said. libvirt was never affected.
- RHCE: VS Code in the browser listens only inside the control node. Before, the other lab VMs and your computer could reach it at its lab address, protected by its password. You still open it at the same `127.0.0.1` address.
- RHCE: the Python packages for the control node are checked against recorded SHA-256 checksums, when they're downloaded and again when the lab installs them. Packages you downloaded with an earlier version stay valid.
- If your session has no `XDG_RUNTIME_DIR`, autorelabel keeps its sockets in `/tmp/autorelabel-<uid>`. It now refuses that folder if another user created it.

### Fixed

Correct answers that were marked wrong:

- RHCSA:
  - an ACL task where the writer was given `rwx` on the directory;
  - a sudo rule written without a run-as list (`%group ALL=ALL`);
  - the lab's time server in a `pool` line;
  - SSH key-only login set with `AuthenticationMethods publickey`;
  - an NFS mount with `x-systemd.automount`;
  - fstab entries with a trailing slash or the type `auto`;
  - a crontab with day names;
  - other valid SELinux types for web content.
- RHCSA: tasks that were graded against the system at grading time, not as it was when you answered:
  - the manual page search: a package installed later added pages;
  - the bzip2 archive: files were added to the directory later;
  - the saved log messages: the service was restarted later;
  - the sudo log entry: the log was rotated.
- RHCSA: two tasks failed whenever any unit on the node had failed, even one that belonged to another task.
- RHCE:
  - a package task with `name` given as a list;
  - the SELinux system role under its `linux-system-roles` name;
  - an `at` job queued hours before grading, in a session that was paused and resumed.

Grading and the exam:

- Grading waits for a node to finish booting before it runs the checks after the reboot. Before, a slow service could be checked while it was still starting.
- A node that refuses to reboot is restarted through the hypervisor at once. A boot that is slow but still moving gets more time before the node is given up.
- "The grader cannot reach nodeX" now also arrives as a desktop notification, and a node that is simply rebooting no longer counts as an incident.
- When grading resumes a paused lab, it sets the VMs' clocks from your computer. Before, they could keep the time at which they were paused.
- A mark you set on a task while the proctor was saving could be lost. Sessions are now saved under a lock.
- libvirt: when Vagrant gave up on a VM that was still booting, the lab build failed. The retry meant for that case now happens.
- The security guide said the lab VMs can't reach your computer. They can, at its address on the lab networks. The guide now says so, and says what VirtualBox's NAT adapter does and does not keep out.

### Changed

- Each graded attempt records which tasks it had. Nothing uses it yet; later versions will.

### For contributors

- Self-test records hold digests of the lab's provisioning, the box build and the check libraries. `selftest --stale` re-runs what was tested before one of them changed, and a release tag is refused while such a record is left.
- A task can set `selftest_alone: true` when one of its tests would destroy what other tasks in the batch hold.
- Checks get `AR_STARTED`, the session's start time.
- CI installs its lint, test and Ansible tools from hash-locked files, and CodeQL scans the Python code, the website's scripts and the workflows.

## 1.1.0 (2026-11-04)

### Added

- `./autorelabel doctor --fix`, and **Fix for me** (`f`) in the text interface's host check, install what the doctor found missing. They show every command with its undo command and ask once, then run the commands in your terminal, so `sudo` asks for your password itself. The run stops at the first command that fails. Only commands tested for your distribution family are run; steps such as Vagrant from the AUR stay yours to do.
- The box build checks the RHEL ISO against the SHA-256 checksums Red Hat publishes for the RHEL 10.0 and 10.2 x86_64 DVDs. A damaged download stops the build before the installer starts, not 10 minutes into it. For other versions the checksum is shown so you can compare it with Red Hat's download page. `box status` shows when the ISO was verified.

### Changed

- Packer plugins are pinned to exact versions (qemu 1.1.7, virtualbox 1.1.5, vagrant 1.1.7), so a new plugin release can't change the box until it has been tested.

### Fixed

- On Debian and Ubuntu, adding HashiCorp's repository no longer stops to ask "Overwrite?" when its key is already installed.

## 1.0.1 (2026-11-04)

### Fixed

- Text in the text interface's dialogs wraps to the dialog's width. Before, the welcome, RHCE download and uninstall dialogs broke lines in the middle of sentences, leaving one or two words on a line of their own.

## 1.0.0 (2026-10-25)

The first release: RHCSA and RHCE practice exams on RHEL 10, graded after a reboot. The [release notes](https://github.com/syed-913/autorelabel-rhcsa-rhce/releases/tag/v1.0.0) list what it does.
