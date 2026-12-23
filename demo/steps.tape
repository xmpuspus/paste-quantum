# The owner's three commands: make a key, add the check, sign a release.
Output tmp/steps.mp4
Source demo/look.tape
Set Height 590

Hide
Type ". demo/stage.sh && rm install.sh && mv plain-install.sh install.sh && cp release-page/tinycat-1.0.0 . && clear"
Enter
Sleep 2s
Show

Sleep 500ms
Type "# 1. Make your key. You do this once."
Enter
Type "sh sign.sh new"
Sleep 300ms
Enter
Sleep 900ms
Type "a long password"
Enter
Sleep 400ms
Type "a long password"
Enter
Sleep 5500ms

Hide
Type "clear"
Enter
Sleep 300ms
Show
Type "# 2. Add the check to your install script. You do this once."
Enter
Type "sh sign.sh add install.sh"
Sleep 300ms
Enter
Sleep 6s

Hide
Type "clear"
Enter
Sleep 300ms
Show
Type "# 3. Sign each release."
Enter
Type "sh sign.sh tinycat-1.0.0"
Sleep 300ms
Enter
Sleep 900ms
Type "a long password"
Enter
Sleep 6s
Type "ls tinycat*"
Sleep 200ms
Enter
Sleep 4s
