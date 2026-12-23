# The owner's three commands: make a key, add the check, sign a release. Needs minisign 2 on PATH.
Output tmp/steps.mp4
Source demo/look.tape
# Smaller letters, because minisign says a lot after it makes a key.
Set FontSize 19
Set Height 730

Hide
Type ". demo/stage.sh && rm install.sh && mv plain-install.sh install.sh && cp release-page/tinycat-1.0.0 . && clear"
Enter
Sleep 2s
Show

Sleep 500ms
Type "# 1. Make your key. You do this once."
Enter
Type "minisign -G"
Sleep 300ms
Enter
Wait+Screen@60s /Password:/
Sleep 500ms
Type "a long password"
Enter
Wait+Screen@60s /one more time/
Sleep 400ms
Type "a long password"
Enter
# minisign works on the password for a second or more. Do not type before it is done.
Wait+Screen@60s /used by default/
Sleep 5s

Hide
Type "clear"
Enter
Sleep 300ms
Show
Type "# 2. Add the check to your install script. You do this once."
Enter
Type "sh add.sh install.sh minisign2.pub"
Sleep 300ms
Enter
Wait+Screen@60s /exit 1/
Sleep 6s

Hide
Type "clear"
Enter
Sleep 300ms
Show
Type "# 3. Sign each release."
Enter
Type "minisign -Sm tinycat-1.0.0"
Sleep 300ms
Enter
Wait+Screen@60s /Password/
Sleep 500ms
Type "a long password"
Enter
Wait+Screen@60s /done/
Sleep 1500ms
Type "ls tinycat*"
Sleep 200ms
Enter
Sleep 4s
