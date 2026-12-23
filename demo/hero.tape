# The main demo: a real install, then the same install after somebody swaps the file.
Output tmp/hero.mp4
Source demo/look.tape
Set Height 830

Hide
Type ". demo/stage.sh && clear"
Enter
Sleep 2s
Show

Sleep 700ms
Type "sh install.sh && tinycat"
Sleep 400ms
Enter
Sleep 4s

Type "# Now somebody swaps the file on your release page."
Sleep 300ms
Enter
Type "cp fake/tinycat-1.0.0 release-page/"
Sleep 300ms
Enter
Sleep 900ms
Type "sh install.sh"
Sleep 400ms
Enter
Sleep 5s
