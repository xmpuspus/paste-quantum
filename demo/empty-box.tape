# The check in busybox, a tiny Linux without signing tools, with the network off. Needs Docker.
Output tmp/empty-box.mp4
Source demo/look.tape
Set Height 650

Hide
Type ". demo/stage.sh && mkdir box && cp check.sh box && cp -R release-page box/real && cp -R fake box/fake && mv box/real/*.minisig2 box/tinycat.minisig2"
Enter
Sleep 1500ms
Type "export KEY=$(sed -n 's/^PQ_OWNER=//p' install.sh | tr -d '\042'); clear"
Enter
Sleep 500ms
Type `docker run --rm -it --network none -e KEY -e PS1='\[\033[1;38;2;201;168;119m\]$\[\033[0m\] ' -v $PWD/box:/demo:ro -w /demo busybox sh`
Enter
Sleep 3s
Type "clear"
Enter
Sleep 500ms
Show

Sleep 500ms
Type "# A tiny Linux box. The network is off."
Enter
Type "uname; ls"
Sleep 200ms
Enter
Sleep 1200ms
Type "which minisign openssl gpg || echo 'none of them is here'"
Sleep 300ms
Enter
Sleep 1800ms
Type "sh check.sh $KEY real/tinycat-1.0.0 tinycat.minisig2"
Sleep 300ms
Enter
Sleep 3s
Type "sh check.sh $KEY fake/tinycat-1.0.0 tinycat.minisig2"
Sleep 300ms
Enter
Sleep 5s

# Leave the box, so Docker removes it.
Hide
Type "exit"
Enter
Sleep 500ms
