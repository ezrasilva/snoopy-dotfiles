-- Snoopy sobre o illogical-impulse: bordas/gaps estilo tirinha + atalho Day/Night.
-- Carregado por custom/general.lua (que vem depois dos padrões do ii, então sobrescreve).
hl.config({
    general = {
        gaps_in = 6,
        gaps_out = 10,
        border_size = 3,
        col = { active_border = "rgb(c8423a)", inactive_border = "rgba(26323a55)" },
    },
    decoration = {
        rounding = 16,
        shadow = { enabled = true, range = 0, render_power = 4, color = "rgba(26323a99)", offset = {0, 6} },
    },
})

-- SUPER+ALT+T alterna Snoopy Day / Night (SUPER+SHIFT+T já é tradução de tela no ii)
hl.bind("SUPER + ALT + T", hl.dsp.exec_cmd("$HOME/.config/hypr/custom/scripts/snoopy-theme.sh toggle"),
    { description = "Snoopy: Day/Night" })

-- ---- Seu PC ----------------------------------------------------------------
hl.monitor({ output = "", mode = "preferred", position = "auto", scale = 1 })
hl.config({
    input = {
        kb_layout = "br", kb_model = "abnt2", kb_options = "caps:escape",
        follow_mouse = 1,
        touchpad = { natural_scroll = true },
    },
})
-- Teclado externo Attack Shark X85 Pro: layout US
hl.device({ name = "gaming-keyboard", kb_layout = "us", kb_model = "pc105", kb_options = "caps:escape" })
-- Workspaces: 1-5 na tela principal, 6-10 na secundária
for i = 1, 10 do
    hl.workspace_rule({ workspace = tostring(i), monitor = (i <= 5) and "eDP-1" or "HDMI-A-1",
                        persistent = true, default = (i == 1 or i == 6) })
end
hl.on("hyprland.start", function()
    hl.exec_cmd("systemd-inhibit --what=handle-lid-switch --who=Hyprland --why=IgnorarTampaFechada sleep infinity")
    hl.exec_cmd("sh -c '[ -x /usr/lib/kdeconnectd ] && /usr/lib/kdeconnectd'")
end)

-- ---- Atalhos Snoopy sem equivalente no ii ----------------------------------
local function rebind(keys, cmd, desc)
    hl.unbind(keys)
    hl.bind(keys, hl.dsp.exec_cmd(cmd), { description = desc })
end
rebind("SUPER + P", "pkill wofi || bash $HOME/.config/wofi/scripts/display-menu.sh", "Snoopy: Telas")
rebind("SUPER + M", "pkill wofi || bash $HOME/.config/wofi/scripts/phone-menu.sh", "Snoopy: Celular")
rebind("SUPER + S", "sh $HOME/.config/hypr/scripts/freeze-screenshot.sh", "Snoopy: Captura congelada")
rebind("SUPER + comma", "$HOME/.local/bin/snoopy-settings", "Snoopy Settings")
hl.window_rule({ match = { class = "^(dev.snoopy.Settings)$" }, float = true, center = true,
                 size = { "(monitor_w*0.62)", "(monitor_h*0.78)" } })

-- Ajustes feitos no Snoopy Settings (opcional)
pcall(dofile, os.getenv("HOME") .. "/.config/snoopy/settings.lua")

-- Blur no terminal (rules.lua desliga blur em todas as janelas)
hl.window_rule({ match = { class = "^(kitty)$" }, no_blur = false })
