# Rex starts both terminal tabs and agent shortcuts through a login shell.
if [[ -n ${REX_BLOCK:-} && -z ${CODEX_THREAD_ID:-} ]]; then
    path=("$HOME/.config/rex/bin" "${(@)path:#$HOME/.config/rex/bin}")
fi
