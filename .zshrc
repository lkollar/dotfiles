### profilng ###################################################################
# zmodload zsh/zprof

### User configuration ########################################################

# Set this before anything else to ensure all commands are available
export PATH=~/bin:~/.local/bin:$PATH

# 'npm config set prefix ~/.npm-global'
export PATH=~/.npm-global/bin:$PATH

if [[ -x /home/linuxbrew/.linuxbrew/bin/brew ]]; then
    BREW_PREFIX=$(/home/linuxbrew/.linuxbrew/bin/brew --prefix)
    export PATH="$PATH:$BREW_PREFIX/bin:$BREW_PREFIX/sbin"
fi

if [[ -x /opt/homebrew/bin/brew ]]; then
    eval "$(/opt/homebrew/bin/brew shellenv zsh)"
    export MANPATH="$MANPATH:/opt/homebrew/share/man"
    # Keep binutils at the end to use macOS tools by default
    export PATH="$PATH:/opt/homebrew/opt/binutils/bin"
fi

# If the entire content fits on the screen, don't clear the screen
export PAGER="less -F -X"

export LANG=en_GB.UTF-8
export TERM=screen-256color

# Load ~/.dircolors if it exists
if [ -f ~/.dircolors ]; then
    # on macos dircolors is called gdircolors (part of coreutils package)
    if command -v gdircolors >/dev/null 2>&1; then
        eval "$(gdircolors -b ~/.dircolors)"
    else
        eval "$(dircolors -b ~/.dircolors)"
    fi
fi

# Colours
alias ls='ls --color=auto'
alias grep='grep --color=auto'
alias fgrep='fgrep --color=auto'
alias egrep='egrep --color=auto'

# Preferred editor for local and remote sessions
if command -v nvim >/dev/null 2>&1; then
    alias vim=nvim
    export EDITOR=nvim
else
    export EDITOR=vim
fi

# Sane man page width
export MANWIDTH=80

OS=$(uname -s)

if [[ $OS = "Darwin" ]]
then
    if [[ -n "$(command -v brew)" ]]; then
        # Use GNU sed by default
        export PATH="$BREW_PREFIX/opt/gnu-sed/libexec/gnubin:$PATH"
        # Binaries installed by 'go install'
        export PATH="$PATH:$HOME/go/bin/"
    fi

    # Needed for gpg: https://stackoverflow.com/a/55032706
    export GPG_TTY=$(tty)
    export PYTHON_CONFIGURE_OPTS="--enable-framework"
elif [[ $OS = "Linux" && -e ~/.ssh/id_rsa.pub ]]; then
    [ $(command -v keychain) ] && eval `keychain -q --eval --agents ssh id_rsa`
fi

# WSL
if [ -f "/proc/version" ] && [[ "$(cat /proc/version)" == *"microsoft"* ]]; then
    set_display() {
        export DISPLAY=`grep -oP "(?<=nameserver ).+" /etc/resolv.conf`:0.0
    }
    set_display
    export PATH=$PATH:/snap/bin
fi

if [[ -z $XDG_CONFIG_HOME ]]; then
    export XDG_CONFIG_HOME="$HOME/.config"
fi

if [[ -e /etc/wsl.conf && -e ~/.ssh/id_rsa.pub ]]
then
    eval $(keychain --quiet --eval --agents ssh id_rsa)
fi

CARGO_ENV="$HOME/.cargo/env"
[ -e $CARGO_ENV ] && . $CARGO_ENV
export PATH=$PATH:$HOME/.cargo/bin

### zplug configuration ########################################################

# NixOS installs zplug into the system profile. Other platforms retain the
# user-managed installation created by the yadm bootstrap.
if [[ -e /etc/NIXOS ]]; then
    ZPLUG_INIT=/run/current-system/sw/share/zplug/init.zsh
else
    ZPLUG_INIT="$HOME/.zplug/init.zsh"
fi

if [[ -r "$ZPLUG_INIT" ]]; then
    source "$ZPLUG_INIT"

    zplug "zsh-users/zsh-history-substring-search"
    zplug "zsh-users/zsh-autosuggestions"
    zplug "zsh-users/zsh-syntax-highlighting"
    zplug "zsh-users/zsh-completions"

    zplug "plugins/colored-man-pages", from:oh-my-zsh
    zplug "plugins/git", from:oh-my-zsh
    zplug "plugins/docker", from:oh-my-zsh

    zplug "jeffreytse/zsh-vi-mode"

    # Install plugins if there are plugins that have not been installed.
    if ! zplug check --verbose; then
        printf "Install? [y/N]: "
        if read -q; then
            echo
            zplug install
        fi
    fi

    # Then, source plugins and add commands to $PATH.
    zplug load # --verbose
else
    print -u2 "zplug is not installed; skipping zsh plugins"
fi

unset ZPLUG_INIT

# Initialize starship prompt
if command -v starship >/dev/null 2>&1; then
    eval "$(starship init zsh)"
fi

eval "$(fzf --zsh)"

command -v claude >/dev/null 2>&1 && alias claude-yolo='claude --dangerously-skip-permissions'

if [ -f ~/.env ]; then
    source ~/.env
fi

path=( ${path:#/usr/local/bin} )

### profilng ###################################################################
# zprof

if command -v wt >/dev/null 2>&1; then eval "$(command wt config shell init zsh)"; fi
