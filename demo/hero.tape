Output tmp/hero.mp4
Source demo/look.tape
Set Height 700
Set FontSize 29
Set TypingSpeed 32ms
Hide
Type 'cd "$MIRROR_DIR" && key=$(sed -n 2p mirror.pub) && list=tools-1.sha256'
Enter
Type "unset NO_COLOR; export PS1='\[\033[1;36m\]$\[\033[0m\] ' && clear"
Enter
Sleep 400ms
Show
Sleep 200ms
Type 'sh sums.sh "$key" "$list" "$list" mirror/*'
Enter
Wait+Screen@20s /ripgrep-16.0.0.tar.gz matches/
Wait+Screen@20s /uv-0.14.0.tar.gz matches/
Sleep 1400ms
Type 'printf x >> mirror/uv-0.14.0.tar.gz'
Enter
Sleep 900ms
Type 'sh sums.sh "$key" "$list" "$list" mirror/*'
Enter
Wait+Screen@20s /uv-0.14.0.tar.gz differs/
Sleep 1800ms
