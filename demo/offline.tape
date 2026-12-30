Output tmp/offline.mp4
Source demo/look.tape
Set Height 558
Set FontSize 25
Hide
Type "export PS1='\[\033[1;36m\]$\[\033[0m\] ' && clear"
Enter
Sleep 500ms
Show
Type "sh try.sh"
Enter
Wait+Screen@20s /114 lines of shell/
Sleep 4s
