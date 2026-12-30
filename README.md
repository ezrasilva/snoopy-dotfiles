# snoopy-dotfiles 🐶

Rice de Hyprland com tema **Peanuts / Snoopy**, em duas variantes:

- **Day**: nuvens creme, céu turquesa, grama verde e coleira vermelha do Snoopy.
- **Night**: céu azul-marinho do Barão Vermelho, lua, texto creme.

Baseado na estrutura de [MathisP75/summer-day-and-night](https://github.com/MathisP75/summer-day-and-night)
(Hyprland + Waybar + Wofi + Kitty). Cores, wallpapers e scripts foram refeitos; os scripts do original que
mexiam em Firefox/WebCord/Obsidian/VSCode foram removidos.

## O que tem
`hypr/` · `waybar/` · `wofi/` · `kitty/` · `sddm/` · `tools/gen-colors.py`

## Dependências
`hyprland (0.56+, config em Lua) hyprpaper waybar wofi kitty jq cliphist wl-clipboard libnotify` + fonte **JetBrainsMono Nerd Font**.
Opcionais: `grimblast hyprpicker` (screenshot), `papirus-icon-theme`.

## Dois modos

### A) Por cima do illogical-impulse (end-4) — recomendado se você já usa
Não substitui nada seu. O shell gera as cores Material You a partir dos wallpapers do Snoopy.
```sh
./install-ii.sh --dry-run   # mostra o que faria
./install-ii.sh             # copia os arquivos e acrescenta 1 linha em custom/general.lua (com backup)
hyprctl reload
```
- `SUPER+ALT+T` alterna **Day/Night** (ou `~/.config/hypr/custom/scripts/snoopy-theme.sh day|night`).
- Aplica bordas vermelhas, gaps e sombra estilo tirinha (`ii/hypr/custom/snoopy.lua`).
- Atalhos extras: `SUPER+P` telas · `SUPER+M` celular · `SUPER+S` captura congelada · `SUPER+,` Snoopy Settings
  (os três primeiros substituem o que o end-4 tiver nessas teclas).
- Pacotes que eles usam: `wofi jq libnotify hyprpicker grimblast wl-clipboard python-gobject gtk4 libadwaita`;
  para o celular, `kdeconnect scrcpy`.
- ⚠️ **Antes de instalar**, ajuste o bloco "Seu PC" em `ii/hypr/custom/snoopy.lua`: ele vem com teclado ABNT2,
  telas `eDP-1` + `HDMI-A-1`, escala 1 e **não suspende ao fechar a tampa**.
- Desfazer: `./install-ii.sh --uninstall` (os menus copiados para `~/.config/wofi` ficam).

### B) Rice completo (Hyprland + Waybar + Wofi + Kitty)
Para quem **não** usa illogical-impulse.
```sh
./install.sh --dry-run
./install.sh             # symlinks em ~/.config (backup *.bak-<data>)
```
⚠️ Substitui `~/.config/hypr`. Ajuste o bloco "AJUSTE PARA O SEU PC" em `hypr/hyprland.lua` (monitor/teclado).

## Tela de bloqueio e tela de login

São duas telas diferentes, e cada uma instala separado:

| Tela | Quando aparece | Feita com | Arquivos |
|---|---|---|---|
| Bloqueio | sessão travada (`SUPER+L`) | hyprlock | `hypr/hyprlock.conf`, `hypr/colors/` |
| Login | ao ligar o PC ou sair da sessão | SDDM | `sddm/snoopy/` |

Antes, salve os wallpapers em `~/Pictures/snoopy-day.png` e `~/Pictures/snoopy-night.png` (veja [Wallpapers](#wallpapers)).

### Bloqueio (hyprlock)
```sh
sudo pacman -S hyprlock ttf-jetbrains-mono-nerd
./install-lock.sh --dry-run
./install-lock.sh            # copia p/ ~/.config/hypr, com backup do que existir
hyprlock                     # testa (desbloqueie com sua senha)
```
- Se você usou o `install.sh` (rice completo), o bloqueio **já está instalado**.
- No illogical-impulse (end-4), ligue também **Configurações → Interface → Use Hyprlock (instead of Quickshell)**.
  Sem isso o `SUPER+L` abre o bloqueio do próprio shell.
- O bloqueio vem na versão Night; para a Day, troque `snoopy-night` por `snoopy-day` na 1ª linha de `~/.config/hypr/hyprlock.conf`.
  No rice completo o seletor de tema faz isso sozinho; no end-4, `SUPER+ALT+T` não muda o bloqueio.

### Login (SDDM)
```sh
sudo pacman -S sddm qt6-5compat qt6-declarative imagemagick ttf-jetbrains-mono-nerd
./install-lock.sh --sddm --dry-run
./install-lock.sh --sddm     # pede sudo
sddm-greeter-qt6 --test-mode --theme /usr/share/sddm/themes/snoopy   # prévia
sudo systemctl enable sddm   # só se o SDDM ainda não for seu gerenciador de login
```
- O fundo vem de `~/Pictures/snoopy-day.png` e o avatar é um recorte central dele. Para escolher outras imagens:
  `SNOOPY_BG=fundo.png SNOOPY_AVATAR=avatar.png ./install-lock.sh --sddm`.
- O layout foi desenhado para 1920x1080; em outra resolução o desfoque atrás dos cartões pode desalinhar.
- O cartão do sistema mostra o nome e o logo da sua distro (lidos de `/etc/os-release` na instalação).
- Desfazer: troque `Current=` em `/etc/sddm.conf.d/theme.conf` pelo tema anterior (o backup fica ao lado).

### Ubuntu
| | 24.04 | 26.04 | 26.10 |
|---|---|---|---|
| Login (SDDM) | não (SDDM é Qt5) | sim | deve funcionar (sem teste) |
| Bloqueio (hyprlock) | não | numa sessão Hyprland | idem |
| Rice completo (`install.sh`) | não | não (Hyprland 0.53, o tema exige 0.56+) | sem teste |

O bloqueio não funciona no GNOME: o hyprlock precisa do Hyprland ou de compositor compatível.

**Login**
```sh
sudo apt install git sddm imagemagick fontconfig curl xz-utils \
  qml6-module-qtquick qml6-module-qtquick-controls qml6-module-qtquick-templates \
  qml6-module-qtquick-window qml6-module-qtqml-workerscript qml6-module-qt5compat-graphicaleffects

# fonte dos ícones (não está no apt); em /usr/local para o login enxergar
curl -fLO https://github.com/ryanoasis/nerd-fonts/releases/latest/download/JetBrainsMono.tar.xz
sudo mkdir -p /usr/local/share/fonts/JetBrainsMonoNF
sudo tar -xf JetBrainsMono.tar.xz -C /usr/local/share/fonts/JetBrainsMonoNF
sudo fc-cache -f

git clone https://github.com/ezrasilva/snoopy-dotfiles && cd snoopy-dotfiles
# salve um wallpaper em ~/Pictures/snoopy-day.png antes do próximo passo
./install-lock.sh --sddm
sddm-greeter-qt6 --test-mode --theme /usr/share/sddm/themes/snoopy   # confira a prévia
sudo dpkg-reconfigure sddm   # só então troque o GDM pelo SDDM
```
Para voltar ao GDM: `sudo dpkg-reconfigure gdm3`.

**Bloqueio** (26.04+, em sessão Hyprland)
```sh
sudo apt install hyprland hyprlock
./install-lock.sh
hyprlock
```
Há [um relato](https://github.com/mikelward/scripts/pull/265) de que o hyprlock 0.9.2 (o do 26.04) cai alguns segundos
depois de bloquear: teste antes de depender dele. O `SUPER+L` não vem configurado; adicione o atalho no seu Hyprland.

A tela de login é baseada no tema [Ronin, de mahaveergurjar](https://github.com/mahaveergurjar/sddm/tree/ronin).

## Snoopy Settings (app de configurações)
`SUPER+,` (ou "Snoopy Settings" no launcher). GTK4 + libadwaita, com o visual do tema (Day/Night):
**Tema** (troca Day/Night e wallpapers), **Aparência** (gaps, borda, arredondamento, sombra, blur, animações),
**Telas** (estender/espelhar, resolução, escala), **Som**, **Energia** (brilho e tempos do hypridle),
**Rede** (Wi-Fi com senha e Bluetooth), **Entrada** (teclado e mouse) e **Atalhos** (busca nos atalhos reais).
Mudanças aplicam ao vivo (`hyprctl eval`) e ficam em `~/.config/snoopy/settings.lua`, lido pelo `hyprland.lua`.
Requer `python-gobject gtk4 libadwaita`.

## Terminal
Kitty afinado (fonte 13, padding, abas arredondadas, cursor com rastro), prompt **powerlevel10k** nas cores do tema
(segue Day/Night) e `ff` = fastfetch com o wallpaper do Snoopy. O `install.sh` acrescenta 1 linha ao `~/.zshrc`
(com backup). Opcionais para cores/sugestões: `sudo pacman -S zsh-autosuggestions zsh-syntax-highlighting fzf`.

## Atalhos principais
`SUPER+Enter` kitty · `SUPER+D` launcher · `SUPER+B` power menu · `SUPER+C` calculadora ·
`SUPER+V` clipboard · `SUPER+.` emoji · `SUPER+SHIFT+T` **trocar Day/Night** · `SUPER+Q` fechar.

## Mudar as cores
Edite as paletas em `tools/gen-colors.py` e rode `python3 tools/gen-colors.py` — regenera hypr, waybar, wofi,
kitty e power-menu de uma vez.

## Wallpapers
Por serem arte da Peanuts Worldwide, **não estão no repo**. Baixe um de dia e um de noite
(ex.: [Snoopy](https://wallpapers.com/snoopy-pictures), [Woodstock](https://wallpapers.com/woodstock-background),
[Peanuts](https://wallpapers.com/peanuts-background)) e salve como `~/Pictures/snoopy-day.png` e
`~/Pictures/snoopy-night.png` (os caminhos ficam em `hypr/hyprpaper/*.conf`).

*Peanuts e Snoopy são marcas de Peanuts Worldwide / Charles M. Schulz. Projeto de fã, sem fins comerciais.*
