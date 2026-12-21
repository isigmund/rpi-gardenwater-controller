#!/usr/bin/env bash
# Installer for rpi-gardenwater-controller (Raspberry Pi OS / Debian / Ubuntu).
#
#   curl -fsSL https://raw.githubusercontent.com/isigmund/rpi-gardenwater-controller/main/install.sh | sudo bash
#
# Options (pass after `bash -s --` when piping):
#   --check        only check the prerequisites, change nothing
#   --no-start     install and enable the service but do not start it
#   --ref REF      branch, tag or commit to install (default: main, env GW_REF)
#   --source DIR   install from a local checkout instead of downloading
#   --uninstall    stop and remove service and program files (keeps config and user)
#   --purge        with --uninstall: also remove config, state and the service user
#   -h, --help     show this help
#
#   curl -fsSL .../install.sh | sudo bash -s -- --check
#
# Re-running upgrades the program files and keeps /etc/gardenwater.toml.
set -euo pipefail

REPO="${GW_REPO:-isigmund/rpi-gardenwater-controller}"
REF="${GW_REF:-main}"
APP_DIR="/opt/rpi-gardenwater-controller"
CONFIG="/etc/gardenwater.toml"
STATE_DIR="/var/lib/gardenwater"
UNIT="/etc/systemd/system/gardenwater.service"
SVC_USER="gardenwater"
MIN_PY_MAJOR=3
MIN_PY_MINOR=11

MODE="install"
START=1
PURGE=0
SOURCE=""
FAILS=0
WARNS=0

if [ -t 1 ]; then
  C_OK=$'\033[32m'; C_WARN=$'\033[33m'; C_FAIL=$'\033[31m'; C_OFF=$'\033[0m'
else
  C_OK=""; C_WARN=""; C_FAIL=""; C_OFF=""
fi

info() { printf '    %s\n' "$*"; }
step() { printf '\n==> %s\n' "$*"; }
ok()   { printf ' %s[ ok ]%s %s\n' "$C_OK" "$C_OFF" "$*"; }
warn() { printf ' %s[warn]%s %s\n' "$C_WARN" "$C_OFF" "$*"; WARNS=$((WARNS + 1)); }
fail() { printf ' %s[FAIL]%s %s\n' "$C_FAIL" "$C_OFF" "$*"; FAILS=$((FAILS + 1)); }
die()  { printf '\n%sERROR:%s %s\n' "$C_FAIL" "$C_OFF" "$*" >&2; exit 1; }

usage() {
  cat <<'EOM'
Usage: install.sh [options]   (when piped: curl -fsSL <url> | sudo bash -s -- [options])
  --check        only check the prerequisites, change nothing
  --no-start     install and enable the service but do not start it
  --ref REF      branch, tag or commit to install (default: main, env GW_REF)
  --source DIR   install from a local checkout instead of downloading
  --uninstall    stop and remove service and program files (keeps config and user)
  --purge        with --uninstall: also remove config, state and the service user
  -h, --help     show this help
EOM
}

have() { command -v "$1" >/dev/null 2>&1; }

# ---------------------------------------------------------------- prerequisites

check_prerequisites() {
  step "Checking prerequisites"

  if [ "$(id -u)" -eq 0 ]; then
    ok "running as root"
  elif [ "$MODE" = "check" ]; then
    warn "not root: the real installation needs root (use sudo)"
  else
    fail "must run as root, e.g.: curl -fsSL <url> | sudo bash"
  fi

  if [ "$(uname -s)" = "Linux" ]; then
    ok "operating system: Linux ($(uname -m))"
  else
    fail "Linux required, found $(uname -s)"
  fi

  local model=""
  if [ -r /proc/device-tree/model ]; then
    model="$(tr -d '\0' </proc/device-tree/model)"
  fi
  case "$model" in
    *"Raspberry Pi"*) ok "hardware: $model" ;;
    *) warn "this does not look like a Raspberry Pi (${model:-model unknown}); GPIO will not work here" ;;
  esac

  if [ -d /run/systemd/system ] && have systemctl; then
    ok "systemd is running"
  else
    fail "systemd is required (no running systemd found)"
  fi

  if have apt-get; then
    ok "package manager: apt"
  else
    fail "apt-get not found: only Debian-based systems (Raspberry Pi OS, Ubuntu) are supported"
  fi

  if have python3; then
    local pyver
    pyver="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
    if python3 -c "import sys; sys.exit(0 if sys.version_info >= ($MIN_PY_MAJOR, $MIN_PY_MINOR) else 1)"; then
      ok "python3 $pyver (>= $MIN_PY_MAJOR.$MIN_PY_MINOR)"
    else
      fail "python3 $pyver is too old, need >= $MIN_PY_MAJOR.$MIN_PY_MINOR (Raspberry Pi OS Bookworm or newer)"
    fi
  else
    warn "python3 not installed yet (will be installed; version is checked afterwards)"
  fi

  if [ -n "$SOURCE" ]; then
    if [ -f "$SOURCE/gardenwater/main.py" ] && [ -f "$SOURCE/systemd/gardenwater.service" ]; then
      ok "local source: $SOURCE"
    else
      fail "--source $SOURCE is not a rpi-gardenwater-controller checkout"
    fi
  else
    if have curl; then
      ok "curl available"
    else
      warn "curl not found (will be installed)"
    fi
    if have curl && curl -fsSI --max-time 10 "https://github.com/$REPO" >/dev/null 2>&1; then
      ok "github.com reachable"
    elif have curl; then
      fail "cannot reach https://github.com/$REPO (network, proxy or wrong GW_REPO?)"
    fi
  fi

  if have tar; then ok "tar available"; else fail "tar not found"; fi

  if ls /dev/gpiochip* >/dev/null 2>&1; then
    ok "GPIO device present ($(echo /dev/gpiochip*))"
  else
    warn "no /dev/gpiochip* found (not a Pi, or GPIO disabled)"
  fi

  if [ -f "$APP_DIR/gardenwater/main.py" ]; then
    info "existing installation found in $APP_DIR: will be upgraded"
  fi
  if [ -f "$CONFIG" ]; then
    info "existing config $CONFIG will be kept"
  fi

  local port
  port="$(configured_port)"
  if have ss && grep -q ":$port\$" < <(ss -ltn 2>/dev/null | awk '{print $4}'); then
    if systemctl is-active --quiet gardenwater 2>/dev/null; then
      info "port $port is in use by the running gardenwater service (it will be restarted)"
    else
      warn "TCP port $port is already in use by another program; change [web] port in $CONFIG"
    fi
  else
    ok "web port $port is free"
  fi

  if [ "$FAILS" -gt 0 ]; then
    printf '\n%s prerequisite check(s) failed. Nothing was changed.\n' "$FAILS" >&2
    exit 1
  fi
}

configured_port() {
  local port=8080
  if [ -f "$CONFIG" ] && have python3; then
    port="$(python3 - "$CONFIG" <<'PY' 2>/dev/null || echo 8080
import sys, tomllib
with open(sys.argv[1], "rb") as f:
    print(tomllib.load(f).get("web", {}).get("port", 8080))
PY
)"
  fi
  echo "$port"
}

# ----------------------------------------------------------------- installation

apt_install() {
  step "Installing system packages"
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  apt-get install -y -qq --no-install-recommends curl ca-certificates tar python3 python3-gpiozero >/dev/null
  ok "python3, python3-gpiozero, curl"

  # GPIO backend: lgpio on Bookworm and newer, RPi.GPIO on older releases.
  if apt-get install -y -qq --no-install-recommends python3-lgpio >/dev/null 2>&1; then
    ok "GPIO backend: python3-lgpio"
  elif apt-get install -y -qq --no-install-recommends python3-rpi.gpio >/dev/null 2>&1; then
    ok "GPIO backend: python3-rpi.gpio"
  else
    warn "no GPIO backend package found (python3-lgpio / python3-rpi.gpio); gpiozero may not work"
  fi

  if python3 -c "import sys; sys.exit(0 if sys.version_info >= ($MIN_PY_MAJOR, $MIN_PY_MINOR) else 1)"; then
    ok "python3 $(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])') is new enough"
  else
    die "python3 >= $MIN_PY_MAJOR.$MIN_PY_MINOR is required (Raspberry Pi OS Bookworm or newer)"
  fi
  python3 -c "import gpiozero" 2>/dev/null || die "python3 cannot import gpiozero after installation"
}

create_user() {
  step "Creating service user"
  if ! getent group gpio >/dev/null; then
    groupadd --system gpio
    warn "group 'gpio' did not exist and was created; make sure /dev/gpiochip* uses it"
  fi
  if id "$SVC_USER" >/dev/null 2>&1; then
    ok "user $SVC_USER exists"
    usermod -a -G gpio "$SVC_USER"
  else
    useradd --system --no-create-home --home-dir "$STATE_DIR" --shell /usr/sbin/nologin \
      --user-group --groups gpio "$SVC_USER"
    ok "user $SVC_USER created (member of group gpio)"
  fi
  install -d -o "$SVC_USER" -g "$SVC_USER" -m 0750 "$STATE_DIR"
}

fetch_source() {
  # Sets SRC_DIR; TMP_DIR is cleaned up by the EXIT trap.
  TMP_DIR="$(mktemp -d)"
  if [ -n "$SOURCE" ]; then
    SRC_DIR="$(cd "$SOURCE" && pwd)"
    ok "using local source $SRC_DIR"
    return
  fi
  step "Downloading $REPO@$REF"
  curl -fsSL --retry 3 --max-time 120 "https://codeload.github.com/$REPO/tar.gz/$REF" -o "$TMP_DIR/src.tar.gz" \
    || die "download failed (check GW_REPO/--ref: $REPO@$REF)"
  mkdir "$TMP_DIR/src"
  tar -xzf "$TMP_DIR/src.tar.gz" -C "$TMP_DIR/src" --strip-components=1 || die "could not unpack the download"
  SRC_DIR="$TMP_DIR/src"
  ok "downloaded and unpacked"
}

install_files() {
  step "Installing program files"
  [ -f "$SRC_DIR/gardenwater/main.py" ] || die "downloaded archive has no gardenwater/main.py"
  [ -f "$SRC_DIR/systemd/gardenwater.service" ] || die "downloaded archive has no systemd unit"
  [ -f "$SRC_DIR/config.example.toml" ] || die "downloaded archive has no config.example.toml"

  local new="$APP_DIR.new" old="$APP_DIR.old"
  rm -rf "$new" "$old"
  mkdir -p "$new"
  cp -R "$SRC_DIR/gardenwater" "$new/gardenwater"
  cp "$SRC_DIR/config.example.toml" "$new/"
  if [ -f "$SRC_DIR/README.md" ]; then cp "$SRC_DIR/README.md" "$new/"; fi
  find "$new" -name '__pycache__' -type d -prune -exec rm -rf {} +
  chown -R root:root "$new"
  chmod -R go-w,a+rX "$new"
  if [ -d "$APP_DIR" ]; then mv "$APP_DIR" "$old"; fi
  mv "$new" "$APP_DIR"
  rm -rf "$old"
  ok "program files in $APP_DIR"

  if [ -f "$CONFIG" ]; then
    ok "config kept: $CONFIG (reference: $APP_DIR/config.example.toml)"
  else
    install -m 0640 -o root -g "$SVC_USER" "$SRC_DIR/config.example.toml" "$CONFIG"
    ok "config created: $CONFIG (check pins and polarity!)"
  fi
  chown root:"$SVC_USER" "$CONFIG"
  chmod 0640 "$CONFIG"

  python3 -I - "$CONFIG" <<'PY' || die "config file $CONFIG is not valid TOML"
import sys, tomllib
with open(sys.argv[1], "rb") as f:
    tomllib.load(f)
PY
  ok "config is valid TOML"
}

install_unit() {
  step "Installing systemd unit"
  install -m 0644 "$SRC_DIR/systemd/gardenwater.service" "$UNIT"
  systemctl daemon-reload
  systemctl enable gardenwater.service >/dev/null 2>&1
  ok "$UNIT installed and enabled (starts at boot)"
}

verify_gpio() {
  step "Verifying GPIO access as user $SVC_USER"
  if (cd "$STATE_DIR" && runuser -u "$SVC_USER" -- env PYTHONPATH="$APP_DIR" python3 -I -c '
import sys
sys.path.insert(0, "'"$APP_DIR"'")
from gpiozero import Device
Device.ensure_pin_factory()
print(type(Device.pin_factory).__name__)
' >"$TMP_DIR/gpio.out" 2>"$TMP_DIR/gpio.err"); then
    ok "pin factory available: $(cat "$TMP_DIR/gpio.out")"
  else
    warn "GPIO not usable: $(tail -n 1 "$TMP_DIR/gpio.err")"
    info "On a Pi check: ls -l /dev/gpiochip*  (should belong to group gpio) and reboot once after the first install."
  fi
}

start_service() {
  if [ "$START" -eq 0 ]; then
    info "not starting the service (--no-start). Start it with: sudo systemctl start gardenwater"
    return
  fi
  step "Starting service"
  systemctl restart gardenwater.service
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    sleep 1
    systemctl is-active --quiet gardenwater.service && break
  done
  if systemctl is-active --quiet gardenwater.service; then
    ok "service is running"
  else
    fail "service did not start; last log lines:"
    journalctl -u gardenwater.service -n 15 --no-pager 2>/dev/null || true
    exit 1
  fi

  local port
  port="$(configured_port)"
  if have curl && curl -fsS --max-time 5 "http://127.0.0.1:$port/api/state" >/dev/null 2>&1; then
    ok "web interface answers on port $port"
  else
    warn "web interface did not answer on port $port (disabled, token set, or still starting)"
  fi
}

summary() {
  local port ip
  port="$(configured_port)"
  ip="$(hostname -I 2>/dev/null | awk '{print $1}')"
  printf '\n%sInstallation finished%s (%s warning(s)).\n\n' "$C_OK" "$C_OFF" "$WARNS"
  cat <<EOM
  Web interface : http://${ip:-<pi-address>}:${port}/
  Test screen   : http://${ip:-<pi-address>}:${port}/test.html
  Config        : $CONFIG   (edit, then: sudo systemctl restart gardenwater)
  Logs          : journalctl -u gardenwater -f
  Status        : systemctl status gardenwater

Before connecting the pump, check wiring and polarity on the test screen:
relays can be switched one by one there, and the inputs are shown live.
Without a [web] token anyone on your network can switch the pump:
set one in $CONFIG or keep the Pi in a trusted network.
EOM
}

uninstall() {
  step "Uninstalling"
  [ "$(id -u)" -eq 0 ] || die "must run as root"
  if have systemctl; then
    systemctl disable --now gardenwater.service >/dev/null 2>&1 || true
  fi
  rm -f "$UNIT"
  if have systemctl; then systemctl daemon-reload || true; fi
  rm -rf "$APP_DIR" "$APP_DIR.new" "$APP_DIR.old"
  ok "service and program files removed"
  if [ "$PURGE" -eq 1 ]; then
    rm -f "$CONFIG"
    rm -rf "$STATE_DIR"
    if id "$SVC_USER" >/dev/null 2>&1; then userdel "$SVC_USER" 2>/dev/null || true; fi
    ok "config, state and service user removed"
  else
    info "kept $CONFIG and user $SVC_USER (use --uninstall --purge to remove them too)"
  fi
}

# ------------------------------------------------------------------------- main

TMP_DIR=""
cleanup() { [ -n "$TMP_DIR" ] && rm -rf "$TMP_DIR"; return 0; }
trap cleanup EXIT

main() {
  while [ $# -gt 0 ]; do
    case "$1" in
      --check) MODE="check" ;;
      --no-start) START=0 ;;
      --ref) [ $# -ge 2 ] || die "--ref needs a value"; REF="$2"; shift ;;
      --source) [ $# -ge 2 ] || die "--source needs a directory"; SOURCE="$2"; shift ;;
      --uninstall) MODE="uninstall" ;;
      --purge) PURGE=1 ;;
      -h|--help) usage; exit 0 ;;
      *) die "unknown option: $1 (see --help)" ;;
    esac
    shift
  done

  case "$MODE" in
    uninstall) uninstall; exit 0 ;;
    check) check_prerequisites; printf '\nAll prerequisites are met (%s warning(s)).\n' "$WARNS"; exit 0 ;;
  esac

  check_prerequisites
  apt_install
  create_user
  fetch_source
  install_files
  install_unit
  verify_gpio
  start_service
  summary
}

# Everything is wrapped in main() and called last, so a truncated download
# (curl | bash) can never run half a script.
main "$@"
