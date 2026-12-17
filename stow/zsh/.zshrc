# Lines configured by zsh-newuser-install
HISTFILE=~/.histfile
HISTSIZE=50000
SAVEHIST=50000
bindkey -e
# End of lines configured by zsh-newuser-install
# The following lines were added by compinstall
zstyle :compinstall filename '/home/valerius/.zshrc'

autoload -Uz compinit
compinit
if [[ -o interactive && $TERM == dumb ]]; then
  export TERM=xterm-256color
fi
# End of lines added by compinstall
eval "$(starship init zsh)"
eval "$(zoxide init zsh)"

eval "$(uv generate-shell-completion zsh)"
eval "$(uvx --generate-shell-completion zsh)"

eval "$(mise activate zsh)"

eval "$(/home/linuxbrew/.linuxbrew/bin/brew shellenv)"

# Set up key bindings
bindkey '^H' backward-kill-word
bindkey ';5D' backward-word
bindkey ';5C' forward-word

# Enable plugins
source /usr/share/zsh/plugins/zsh-autosuggestions/zsh-autosuggestions.zsh
source /usr/share/doc/pkgfile/command-not-found.zsh
source /usr/share/zsh/plugins/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh
source /usr/share/nvm/init-nvm.sh

# Set XDG Base Directory Environment Variables
export XDG_CONFIG_HOME="$HOME/.config"
export XDG_DATA_HOME="$HOME/.local/share"
export XDG_CACHE_HOME="$HOME/.cache"
export XDG_STATE_HOME="$HOME/.local/state"

# Set application-specific environment variables using XDG Base Directory paths
export BUN_INSTALL="$XDG_DATA_HOME"/bun
export CARGO_HOME="$XDG_DATA_HOME"/cargo
export COPILOT_HOME="$XDG_CONFIG_HOME"/copilot
export npm_config_cache="$XDG_CACHE_HOME/npm"
export NUGET_PACKAGES="$XDG_CACHE_HOME"/NuGetPackages

# Set PATH variables 
export PATH="$PATH
:/home/valerius/.local/bin
:/home/valerius/dotfiles/scripts
:/home/valerius/.cargo/bin"
export EDITOR="nvim"

# Custom Alias Commands
a() {
    local command="$1"
    shift

    case "$command" in
        "pc")
            echo "Performing conventional commit..."
            echo "Current git status:"
            git status
            echo "Select conventional commit type:"
            choice=$(gum choose "feat" "fix" "docs" "style" "refactor" "test" "chore")
            if [ -z "$choice" ]; then
                echo "No commit type selected. Aborted."
                return 1
            fi

            allcommits=$(git log --pretty=format:"%s")
            previous_scopes=(${(@f)$(printf '%s\n' "$allcommits" | sed -E -n 's/^[a-z]+\(([a-zA-Z0-9_-]+)\)!?:.*$/\1/p' | sort -u)})
            
            scope=$(gum choose  "None" "Other" "${previous_scopes[@]}")
            if [ "$scope" = "Other" ]; then
                scope=$(gum input --placeholder "Enter custom scope")
            elif [ "$scope" = "None" ]; then
                scope=""
            fi

            msg=$(gum input --placeholder "Commit message")
            if [ -z "$msg" ]; then
                echo "Commit message cannot be empty."
                return 1
            fi

            if [ -n "$scope" ]; then
                full_msg="$choice($scope): $msg"
            else
                full_msg="$choice: $msg"
            fi

            echo "Committing with message: $full_msg"
            gum confirm "Stage all changes, commit, and push?" || { echo "Commit aborted."; return 1; }

            git add . && git commit -m "$full_msg" && git push
            ;;
        "ruc")
            gum confirm "This will reset all changes and cannot be undone. Proceed?" || { echo "Operation cancelled."; return 1; }
            git reset --hard HEAD && git clean -fd
            ;;
        "gs")
            git status
            ;;
        "cvb")
            echo "Creating Vault Backup..."
            echo "Current git status:"
            git status
            commit_msg=$(echo "vault backup: $(date +'%Y-%m-%d %H:%M:%S')")
            echo "Commit message: $commit_msg"
            echo "Confirm?"
            gum confirm "Stage all changes, commit, and push?" || { echo "Commit aborted."; return 1; }

            git add . && git commit -m "$commit_msg" && git push
            ;;
        *)
            echo "Unknown command: $command"
            return 1
            ;;
    esac
}

LAST_REPO=""

cd() {
    builtin cd "$@"
    git rev-parse 2>/dev/null

    if [ $? -eq 0 ]; then
        if [ "$LAST_REPO" != $(basename $(git rev-parse --show-toplevel)) ]; then
            onefetch
            LAST_REPO=$(basename $(git rev-parse --show-toplevel))
        fi
    fi
}

alias ls='eza'
alias ll='eza -l --icons'
alias la='eza -la --icons'
alias lt='eza --tree --icons'

alias cat='bat'
alias grep='rg'
alias :q='exit'
alias update='sudo pacman -Syu'
alias please='sudo'

alias eject-usb='read -p "Device (e.g. sdb): " dev && udisksctl unmount -b /dev/${dev}1 && udisksctl power-off -b /dev/${dev}'

copy() {
    printf '\e]52;c;%s\a' "$(base64 | tr -d '\n')"
}

setopt AUTO_CD
setopt HIST_IGNORE_ALL_DUPS
setopt SHARE_HISTORY
setopt CORRECT
setopt GLOB_DOTS

# Run on startup
fastfetch
echo ""
onefetch 2>/dev/null
