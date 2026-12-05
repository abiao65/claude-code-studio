#!/bin/bash -p
# store-send's install (DETAILS §5, BUILD.md). Three modes:
#
#   bundle <commit>     As Owner, never root: packs exactly that reviewed commit into
#                       /private/tmp/store-send-install.bundle for the root step to read. Nothing running as root
#                       reads Owner's repository (git trusts a repository owned by the user in SUDO_UID).
#   install <commit>    As root, with sudo (Owner's Mac password), and only as /private/var/root/store-send-install.sh,
#                       the copy of this file whose hash he compared (his account can change the repository's): fetches that commit from the bundle into a fresh
#                       root-owned repository with no inherited settings, builds it with the Command Line Tools
#                       compiler, signs it with hardened runtime, refuses a binary holding any test marker, prints the
#                       commit and hashes and waits for Owner to type "install", then stages the copy, re-binds the
#                       key (the old tool, run as Owner) and moves the copy into place, re-hashing it there.
#   dry-run <commit>    As Owner, never root: the same fetch, build, sign, scan and hash into a scratch folder, to
#                       prove those steps without root. Nothing is installed.
#
# Every program is called by absolute path; root mode takes no folder or path argument; the environment is replaced.
set -u
umask 022
LC_ALL=C; export LC_ALL   # bytes, so a pattern below means the same whatever the Terminal's language

GIT=/Library/Developer/CommandLineTools/usr/bin/git
SWIFTC=/Library/Developer/CommandLineTools/usr/bin/swiftc
SDK=/Library/Developer/CommandLineTools/SDKs/MacOSX.sdk
CODESIGN=/usr/bin/codesign
SHASUM=/usr/bin/shasum
GREP=/usr/bin/grep
TAR=/usr/bin/tar
MKTEMP=/usr/bin/mktemp
RM=/bin/rm
MKDIR=/bin/mkdir
CHMOD=/bin/chmod
CHOWN=/usr/sbin/chown
MV=/bin/mv
CP=/bin/cp
ENV=/usr/bin/env
SUDO=/usr/bin/sudo
ID=/usr/bin/id
STAT=/usr/bin/stat
SED=/usr/bin/sed
REPO=/Users/you/Summercloude/claude-agents
BUNDLE=/private/tmp/store-send-install.bundle
DEST=/usr/local/libexec/summercloude
STAGE=$DEST/.staging
SELF=/private/var/root/store-send-install.sh   # the copy of this file Owner compared; install mode runs only as it
APP_LINE='^([0-9]{6,12}) (/Users/you/Summercloude/[A-Za-z0-9_/-]*[A-Za-z0-9_-]) ([A-Za-z0-9 :&+,.()-]+)$'
AWK=/usr/bin/awk
SORT=/usr/bin/sort
UNIQ=/usr/bin/uniq
CLEAN_ENV=("PATH=/usr/bin:/bin" "LANG=en_US.UTF-8" "TZ=Asia/Singapore")

say() { printf '%s\n' "$*"; }
die() { printf '\nSTOPPED: %s\n' "$*" >&2; exit 1; }

mode=${1:-}
commit=${2:-}
[[ "$commit" =~ ^[0-9a-f]{40}$ ]] || die "give the reviewed commit's full 40-character hash"

sha() { "$SHASUM" -a 256 "$1" | "$SED" 's/ .*//'; }

# Fetch, build, sign, scan and hash into $1 (a fresh folder). Runs with an empty environment.
build_into() {
  local w=$1
  "$MKDIR" -p "$w/home" "$w/tmp" "$w/src" "$w/out" || die "can't make the build folders"
  "$ENV" -i "${CLEAN_ENV[@]}" HOME="$w/home" GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null \
    "$GIT" init -q --bare --template= "$w/repo.git" || die "git init failed"
  "$ENV" -i "${CLEAN_ENV[@]}" HOME="$w/home" GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null \
    "$GIT" -C "$w/repo.git" fetch -q "$BUNDLE" "+refs/heads/store-send-install:refs/heads/x" || die "the bundle can't be read"
  local got
  got=$("$ENV" -i "${CLEAN_ENV[@]}" HOME="$w/home" GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null \
    "$GIT" -C "$w/repo.git" rev-parse --verify "refs/heads/x^{commit}") || die "no commit in the bundle"
  [ "$got" = "$commit" ] || die "the bundle holds $got, not the reviewed commit $commit"
  "$ENV" -i "${CLEAN_ENV[@]}" HOME="$w/home" GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null \
    "$GIT" -C "$w/repo.git" archive --format=tar "$commit" tools/store-send tools/submission_check.py \
    | "$TAR" -x -C "$w/src" || die "the commit's files can't be exported"
  "$ENV" -i "${CLEAN_ENV[@]}" HOME="$w/home" TMPDIR="$w/tmp" \
    "$SWIFTC" -O -swift-version 5 -sdk "$SDK" -o "$w/out/store-send" "$w/src/tools/store-send/Sources/"*.swift \
    > "$w/build.log" 2>&1 || die "the build failed (see $w/build.log)"
  "$ENV" -i "${CLEAN_ENV[@]}" "$CODESIGN" -s - -o runtime -f "$w/out/store-send" 2>/dev/null || die "signing failed"
  "$ENV" -i "${CLEAN_ENV[@]}" "$CODESIGN" -dv "$w/out/store-send" 2>&1 | "$GREP" -q "runtime" || die "not hardened"
  for marker in 127.0.0.1 STANDIN http:// STORE_SEND_TEST; do
    if "$GREP" -a -q -F "$marker" "$w/out/store-send"; then die "the built tool holds a test marker ($marker): refused"; fi
  done
  "$CP" "$w/src/tools/submission_check.py" "$w/out/submission_check.py" || die "the check can't be copied"
  local list=$w/src/tools/store-send/app-ids.txt apps bad twice
  "$GREP" -v -e '^#' -e '^[[:space:]]*$' "$list" > "$w/out/apps.txt"
  [ -s "$w/out/apps.txt" ] || die "no apps in app-ids.txt"
  if "$GREP" -q -v -E "$APP_LINE" "$w/out/apps.txt"; then die "a line of app-ids.txt isn't <id> <repository> <name>"; fi
  if "$GREP" -q -e '/\.\.*/' -e '//' "$w/out/apps.txt"; then die "a repository in app-ids.txt isn't a plain path"; fi
  twice=$("$AWK" '{print $1}' "$w/out/apps.txt" | "$SORT" | "$UNIQ" -d)
  [ -z "$twice" ] || die "an app is in app-ids.txt twice"
  apps=$("$SED" -E "s#$APP_LINE#\"\\1\":\"\\2\"#" "$w/out/apps.txt" | "$SED" -e :a -e '$!N;s/\n/,/;ta')
  [ -n "$apps" ] || die "the app list can't be written"
  printf '{"commit":"%s","tool_sha256":"%s","check_sha256":"%s","apps":{%s}}\n' \
    "$commit" "$(sha "$w/out/store-send")" "$(sha "$w/out/submission_check.py")" "$apps" > "$w/out/manifest.json"
}

case "$mode" in
bundle)
  [ "$("$ID" -u)" != 0 ] || die "bundle runs as you, never as root"
  "$RM" -f "$BUNDLE"
  "$GIT" -C "$REPO" branch -f store-send-install "$commit" >/dev/null || die "that commit isn't in $REPO"
  "$GIT" -C "$REPO" bundle create -q "$BUNDLE" refs/heads/store-send-install || die "the bundle wasn't made"
  "$GIT" -C "$REPO" branch -D store-send-install >/dev/null
  say "Bundle ready: $BUNDLE (commit $commit). Next: the steps you were given, in order."
  ;;
dry-run)
  [ "$("$ID" -u)" != 0 ] || die "dry-run runs as you, never as root"
  BUNDLE=${STORE_SEND_DRY_BUNDLE:-$BUNDLE}   # tests use their own bundle; install mode always reads the fixed one
  w=$("$MKTEMP" -d "${TMPDIR:-/private/tmp}/store-send-dry.XXXXXX") || die "no scratch folder"
  build_into "$w"
  say "dry-run: commit $commit"
  say "  tool  $(sha "$w/out/store-send")"
  say "  check $(sha "$w/out/submission_check.py")"
  say "  built in $w/out (nothing installed)"
  ;;
install)
  [ "$0" = "$SELF" ] || die "install runs only as $SELF, the copy you compared"
  [ "$("$ID" -u)" = 0 ] || die "install runs as root: sudo /bin/bash -p $SELF install <commit>"
  [ "$("$STAT" -f '%u %Lp %HT' "$SELF")" = "0 600 Regular File" ] || die "$SELF must be a plain file only root can open"
  ruid=${SUDO_UID:-}
  [[ "$ruid" =~ ^[0-9]+$ ]] && [ "$ruid" != 0 ] || die "run it with sudo from your own account"
  [ $# -eq 2 ] || die "install takes the commit only"
  w=$("$MKTEMP" -d /private/var/root/store-send-build.XXXXXX) || die "no root-owned build folder"
  "$CHMOD" 700 "$w"
  build_into "$w"
  tool_sha=$(sha "$w/out/store-send"); check_sha=$(sha "$w/out/submission_check.py")
  say ""
  say "store-send, commit $commit"
  say "  tool  $tool_sha"
  say "  check $check_sha"
  say "  apps  each with the only folder its record may come from:"
  "$SED" 's/^/    /' "$w/out/apps.txt"
  printf 'Type install to install this copy, anything else to stop: '
  read -r answer < /dev/tty
  [ "$answer" = "install" ] || die "not installed"
  "$MKDIR" -p "$DEST" && "$CHOWN" root:wheel "$DEST" && "$CHMOD" 755 "$DEST" || die "can't make $DEST"
  trap '' INT HUP TERM   # from staging to the move, a key's only reader must not be stranded
  ruser_home=$(/usr/bin/dscl . -read "/Users/$(/usr/bin/id -nu "$ruid")" NFSHomeDirectory 2>/dev/null | "$SED" 's/^NFSHomeDirectory: //')
  if [ -x "$STAGE/store-send" ] && [ -f "$STAGE/manifest.json" ]; then
    # An earlier install was cut short. Its staged copy is moved in only if it reads exactly one item (the re-bind
    # finished); otherwise it never got the key, and the installed copy still reads its own: the stage is deleted.
    vk=4
    if [ -f "$ruser_home/Library/Keychains/store-send.keychain-db" ]; then
      say "An earlier install was cut short. Your keychain passphrase, to see whether its staged copy holds the key"
      say "(Ctrl-C can't stop this prompt; a wrong passphrase stops the install and keeps everything as it is):"
      "$SUDO" -u "#$ruid" "$ENV" -u SUDO_TTY "$STAGE/store-send" verify-key --unlock; vk=$?
    fi
    case $vk in
      0) say "Its staged copy holds the key; finishing that install first."
         for f in store-send submission_check.py manifest.json; do "$MV" -f "$STAGE/$f" "$DEST/$f" || die "moving $f failed"; done ;;
      4) : ;;  # the staged copy surely never got the key; the installed copy keeps its own
      *) die "the staged copy couldn't be checked (exit $vk); nothing was changed and it is kept. Run the install again." ;;
    esac
    "$RM" -rf "$STAGE"
  fi
  "$RM" -rf "$STAGE"; "$MKDIR" -m 755 "$STAGE" || die "can't make the staging folder"
  "$CP" "$w/out/store-send" "$w/out/submission_check.py" "$w/out/manifest.json" "$STAGE/" || die "staging failed"
  "$CHOWN" root:wheel "$STAGE/"*; "$CHMOD" 755 "$STAGE/store-send"; "$CHMOD" 644 "$STAGE/submission_check.py" "$STAGE/manifest.json"
  [ "$(sha "$STAGE/store-send")" = "$tool_sha" ] && [ "$(sha "$STAGE/submission_check.py")" = "$check_sha" ] \
    || { "$RM" -rf "$STAGE"; die "the staged copy doesn't match the printed hash: removed"; }
  if [ -x "$DEST/store-send" ] && [ -f "$ruser_home/Library/Keychains/store-send.keychain-db" ]; then
    say "Re-binding the key to the new copy (your keychain passphrase, at Apple's prompt):"
    # newer sudo versions set SUDO_TTY, which copies already installed don't accept
    "$SUDO" -u "#$ruid" "$ENV" -u SUDO_TTY "$DEST/store-send" rebind --to "$STAGE/store-send" \
      || { "$RM" -rf "$STAGE"; die "the re-bind failed; the old copy and its key are unchanged"; }
  fi
  for f in store-send submission_check.py manifest.json; do "$MV" -f "$STAGE/$f" "$DEST/$f" || die "moving $f failed"; done
  "$RM" -rf "$STAGE"
  trap - INT HUP TERM
  [ "$(sha "$DEST/store-send")" = "$tool_sha" ] && [ "$(sha "$DEST/submission_check.py")" = "$check_sha" ] \
    || die "the installed copy doesn't match the printed hash: do not use it"
  "$RM" -rf "$w"
  say "Installed in $DEST. Check: $CODESIGN -dv $DEST/store-send shows runtime."
  ;;
*)
  die "usage: install.sh bundle|dry-run|install <commit>"
  ;;
esac
