Loop Blade - an Idle Slayer bot for Windows and Linux
https://github.com/Prommerbua/loop-blade

HOW TO START
1. Extract the archive anywhere (a normal folder like Downloads is fine):
       tar xzf LoopBlade-*-linux-x64.tar.gz
2. Optional: run ./install.sh from the extracted LoopBlade folder. It copies the program to
   ~/.local/share/loop-blade and adds "Loop Blade" to your application menu.
   Without it, just run ./LoopBlade from the extracted folder.
3. Start Idle Slayer in a 1280x720 window and keep it in front.
4. Open Loop Blade, check the settings, and press Start.

Your settings (config.toml) and the logs are saved in the folder the program runs from: the extracted folder,
or ~/.local/share/loop-blade if you used install.sh (installing again keeps them).
config.example.toml explains every setting.

UPDATING FROM IDLE RUNNER (2.x)
Idle Runner is now called Loop Blade. If you installed it with install.sh, run the new ./install.sh: it moves
your settings, state and logs from ~/.local/share/idle-runner and replaces the old menu entry. Otherwise copy
config.toml and state.json from your old IdleRunner folder into the new LoopBlade folder.

REQUIREMENTS
- A distro with glibc 2.35 or newer (Ubuntu 22.04, Fedora 36 or newer).
- The game in a 1280x720 window under X11 or XWayland.
- If the window doesn't open, install Qt's X11 cursor library: sudo apt install libxcb-cursor0
  (Fedora: sudo dnf install xcb-util-cursor).

TO CHECK THE DOWNLOAD
Put the .sha256 file next to the archive and run:
    sha256sum -c LoopBlade-*-linux-x64.tar.gz.sha256
The source code is on GitHub; you can also run it from source.

The bot only looks at the pixels of the game window and sends keys and mouse clicks. It never reads or
changes the game's memory, files or network traffic, and it never spends jewels.
