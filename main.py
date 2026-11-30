import threading
import yt_dlp
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.slider import Slider
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.graphics import Color, RoundedRectangle
from kivy.core.window import Window
from kivy.clock import Clock
from kivy.utils import platform

if platform == "android":
    from jnius import autoclass
    MediaPlayer = autoclass("android.media.MediaPlayer")
    AudioManager = autoclass("android.media.AudioManager")

Window.clearcolor = (0.05, 0.06, 0.08, 1)

PLAYLISTS = {
    "Feel Good Vibes": {
        "creator": "Creator Mukis",
        "accent": (0.20, 0.78, 0.72, 1),
        "tracks": [
            {"title": "Lofi Drift", "artist": "Knowmadic", "query": "Lofi Drift Knowmadic", "duration": "03:15", "lyrics": "I'm drifting on a\nwave tonight...\n\nI'm drifting on a\nwave tonight...\n\nI'm drifting on a\nwave tonight..."},
            {"title": "Mann Mera", "artist": "Gajendra Verma", "query": "Mann Mera Gajendra Verma", "duration": "03:24", "lyrics": "Mann mera maane na,\nMann mera jaane na,\nKaise yeh samjhaoon isko,\nKya isko hua hai."},
            {"title": "Golden Hour", "artist": "Harmony Mix", "query": "Golden Hour chill song", "duration": "03:08", "lyrics": "Warm glow fading on the wall,\nQuiet steps inside the hall,\nLet the rhythm take control,\nSoft melody inside the soul."},
        ],
    },
    "Trending Now": {
        "creator": "Top Hits",
        "accent": (0.95, 0.45, 0.25, 1),
        "tracks": [
            {"title": "Saware", "artist": "Arijit Singh", "query": "Saware Arijit Singh", "duration": "05:21", "lyrics": "Main chala jahan,\nTu wahan chali,\nSaaya banke tera,\nMain hoon saath piya."},
            {"title": "Likh Dega Ke Jaani", "artist": "Gold E Gill", "query": "Likh Dega Ke Jaani", "duration": "03:58", "lyrics": "Likh dega ke jaani,\nTu bhool gayi mainu,\nPar dil ton main taan,\nAaj vi chaahunda mainu."},
        ],
    },
    "Top 50 Charts": {
        "creator": "Daily Chart",
        "accent": (0.35, 0.58, 0.96, 1),
        "tracks": [
            {"title": "Pagla Pagli 2", "artist": "ZB", "query": "Pagla Pagli 2 ZB", "duration": "03:34", "lyrics": "Raat lambi aur baatein gehri,\nYaadon ki chadar mein lipti dopehri,\nDil samajhta nahi kyun,\nKisko dhoondhta hai har ghadi."},
        ],
    },
}


def _fmt_ms(ms):
    if not ms or ms < 0:
        return "00:00"
    sec = int(ms // 1000)
    m, s = divmod(sec, 60)
    return f"{m:02d}:{s:02d}"


def _left_label(text, font_size="13sp", bold=False, color=(1, 1, 1, 1), size_hint=(1, None), height=28):
    lbl = Label(
        text=text,
        font_size=font_size,
        bold=bold,
        color=color,
        size_hint=size_hint,
        height=height,
        halign="left",
        valign="middle"
    )
    lbl.bind(size=lbl.setter("text_size"))
    return lbl


class DarkCard(BoxLayout):
    def __init__(self, bg=(0.10, 0.11, 0.15, 1), rad=16.0, **kwargs):
        super().__init__(**kwargs)
        self._rad = [float(rad)]
        with self.canvas.before:
            Color(*bg)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=self._rad)
        self.bind(pos=self._upd, size=self._upd)

    def _upd(self, inst, val):
        self._rect.pos = inst.pos
        self._rect.size = inst.size


class HarmonyLivePlayer(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=10, spacing=8, **kwargs)

        self.current_playlist_name = "Feel Good Vibes"
        self.current_track_idx = 0
        self.is_playing = False
        self.is_paused = False
        self.is_seeking = False
        self.shuffle_on = False
        self.repeat_on = False
        self.stream_cache = {}
        self.search_results = []
        self.player = MediaPlayer() if platform == "android" else None

        self.seek_bar = None
        self.cur_time_lbl = None
        self.dur_time_lbl = None
        self.main_play_btn = None
        self.player_status_lbl = None

        self.screen_container = FloatLayout(size_hint=(1, 0.91))
        self.add_widget(self.screen_container)

        self.nav_bar = DarkCard(
            orientation="horizontal",
            size_hint=(1, 0.09),
            bg=(0.08, 0.09, 0.12, 1),
            rad=14.0,
            padding=[6, 4],
            spacing=6
        )
        self.nav_buttons = {}
        for key, label_txt in [
            ("home", "Home"),
            ("explore", "Explore"),
            ("playlist", "Playlist"),
            ("player", "Player"),
            ("lyrics", "Lyrics"),
        ]:
            b = Button(
                text=label_txt,
                font_size="11sp",
                bold=True,
                background_normal="",
                background_color=(0.14, 0.16, 0.22, 1),
                color=(0.82, 0.86, 0.94, 1)
            )
            b.bind(on_press=lambda inst, s=key: self.show_screen(s))
            self.nav_buttons[key] = b
            self.nav_bar.add_widget(b)
        self.add_widget(self.nav_bar)

        self.show_screen("home")
        Clock.schedule_interval(self._tick_progress, 1.0)

    def _current_track(self):
        if self.current_playlist_name == "Search Results" and self.search_results:
            tracks = self.search_results
        else:
            tracks = PLAYLISTS[self.current_playlist_name]["tracks"]
        self.current_track_idx = max(0, min(self.current_track_idx, len(tracks) - 1))
        return tracks[self.current_track_idx]

    def _set_nav_active(self, active_key):
        for k, btn in self.nav_buttons.items():
            if k == active_key:
                btn.background_color = (0.95, 0.45, 0.25, 1)
                btn.color = (1, 1, 1, 1)
            else:
                btn.background_color = (0.14, 0.16, 0.22, 1)
                btn.color = (0.82, 0.86, 0.94, 1)

    def show_screen(self, name):
        self._set_nav_active(name)
        self.screen_container.clear_widgets()
        if name == "home":
            self.screen_container.add_widget(self._build_home())
        elif name == "explore":
            self.screen_container.add_widget(self._build_explore())
        elif name == "playlist":
            self.screen_container.add_widget(self._build_playlist_detail())
        elif name == "player":
            self.screen_container.add_widget(self._build_player_screen())
        elif name == "lyrics":
            self.screen_container.add_widget(self._build_lyrics_screen())

    def _build_home(self):
        root = BoxLayout(orientation="vertical", spacing=8, size_hint=(1, 1), pos_hint={"x": 0, "y": 0})

        top = BoxLayout(size_hint=(1, 0.08), spacing=8)
        top.add_widget(_left_label("HARMONY", font_size="18sp", bold=True, color=(0.95, 0.48, 0.28, 1), size_hint=(0.75, 1)))
        go_search = Button(
            text="Search",
            size_hint=(0.25, 1),
            font_size="12sp",
            bold=True,
            background_normal="",
            background_color=(0.95, 0.45, 0.25, 1)
        )
        go_search.bind(on_press=lambda inst: self.show_screen("explore"))
        top.add_widget(go_search)
        root.add_widget(top)

        root.add_widget(_left_label("Good Evening", font_size="20sp", bold=True, color=(1, 1, 1, 1), size_hint=(1, 0.065)))
        root.add_widget(_left_label("Trending Now", font_size="15sp", bold=True, color=(0.95, 0.96, 1, 1), size_hint=(1, 0.055)))

        cards_grid = GridLayout(cols=2, spacing=8, size_hint=(1, 0.46))
        tiles = [
            ("Feel Good Vibes", "Creator Mukis", (0.20, 0.72, 0.68, 1), "playlist"),
            ("Trending Now", "Top Hits", (0.92, 0.44, 0.24, 1), "playlist"),
            ("Feel Good Vibes", "Now Playing", (0.35, 0.55, 0.88, 1), "player"),
            ("Trending Now", "Lyrics View", (0.65, 0.35, 0.78, 1), "lyrics"),
        ]
        for pl_n, t_sub, col, target in tiles:
            c = DarkCard(orientation="vertical", bg=(0.12, 0.13, 0.18, 1), rad=16.0, padding=10, spacing=4)
            banner = DarkCard(size_hint=(1, 0.58), bg=col, rad=12.0, padding=6)
            banner.add_widget(Label(text=pl_n, font_size="13sp", bold=True, color=(1, 1, 1, 1)))
            c.add_widget(banner)
            c.add_widget(_left_label(t_sub, font_size="11sp", color=(0.72, 0.78, 0.88, 1), size_hint=(1, 0.18)))
            btn = Button(
                text="OPEN",
                size_hint=(1, 0.24),
                font_size="11sp",
                bold=True,
                background_normal="",
                background_color=(0.18, 0.20, 0.28, 1)
            )
            btn.bind(on_press=lambda inst, p=pl_n, tg=target: self._open_from_home(p, tg))
            c.add_widget(btn)
            cards_grid.add_widget(c)
        root.add_widget(cards_grid)

        root.add_widget(_left_label("Your Library", font_size="15sp", bold=True, color=(1, 1, 1, 1), size_hint=(1, 0.06)))

        lib_row = BoxLayout(size_hint=(1, 0.28), spacing=8)
        for lbl_t, pl_n in [("Playlists", "Feel Good Vibes"), ("Top 50 Charts", "Top 50 Charts")]:
            box = DarkCard(orientation="vertical", bg=(0.11, 0.12, 0.17, 1), rad=14.0, padding=10)
            b = Button(
                text=lbl_t,
                font_size="14sp",
                bold=True,
                background_normal="",
                background_color=(0.16, 0.18, 0.25, 1),
                color=(0.95, 0.96, 1, 1)
            )
            b.bind(on_press=lambda inst, p=pl_n: self._open_playlist(p))
            box.add_widget(b)
            lib_row.add_widget(box)
        root.add_widget(lib_row)
        return root

    def _open_from_home(self, pl_name, target):
        if pl_name in PLAYLISTS:
            self.current_playlist_name = pl_name
            self.current_track_idx = 0
        self.show_screen(target)

    def _open_playlist(self, pl_name):
        if pl_name in PLAYLISTS:
            self.current_playlist_name = pl_name
            self.current_track_idx = 0
        self.show_screen("playlist")

    def _build_explore(self):
        root = BoxLayout(orientation="vertical", spacing=8, size_hint=(1, 1), pos_hint={"x": 0, "y": 0})

        s_bar = BoxLayout(size_hint=(1, 0.09), spacing=8)
        self.search_box = TextInput(
            hint_text="Online gaana search karein...",
            multiline=False,
            size_hint=(0.76, 1),
            background_color=(0.14, 0.15, 0.20, 1),
            foreground_color=(1, 1, 1, 1),
            hint_text_color=(0.6, 0.65, 0.72, 1),
            padding=[12, 10]
        )
        self.search_box.bind(on_text_validate=lambda inst: self._run_online_search())
        s_btn = Button(
            text="GO",
            size_hint=(0.24, 1),
            font_size="12sp",
            bold=True,
            background_normal="",
            background_color=(0.95, 0.45, 0.25, 1)
        )
        s_btn.bind(on_press=lambda inst: self._run_online_search())
        s_bar.add_widget(self.search_box)
        s_bar.add_widget(s_btn)
        root.add_widget(s_bar)

        self.explore_status = _left_label("Presets ya online search se gaana play karein", font_size="12sp", color=(0.72, 0.82, 0.95, 1), size_hint=(1, 0.06))
        root.add_widget(self.explore_status)

        chips = BoxLayout(size_hint=(1, 0.08), spacing=6)
        for ch in ["Arijit Sad", "Lofi", "Desi Hip Hop", "All Presets"]:
            btn = Button(
                text=ch,
                font_size="11sp",
                bold=True,
                background_normal="",
                background_color=(0.15, 0.17, 0.23, 1),
                color=(0.9, 0.93, 1, 1)
            )
            btn.bind(on_press=lambda inst, q=ch: self._chip_action(q))
            chips.add_widget(btn)
        root.add_widget(chips)

        sc = ScrollView(size_hint=(1, 0.77))
        self.explore_list = GridLayout(cols=1, spacing=7, size_hint_y=None)
        self.explore_list.bind(minimum_height=self.explore_list.setter("height"))
        sc.add_widget(self.explore_list)
        root.add_widget(sc)

        self._show_preset_tracks()
        return root

    def _chip_action(self, ch):
        if ch == "All Presets":
            self.search_results = []
            self._show_preset_tracks()
        else:
            self.search_box.text = ch
            self._run_online_search()

    def _show_preset_tracks(self):
        self.explore_list.clear_widgets()
        for pl_name, pl_data in PLAYLISTS.items():
            for idx, tr in enumerate(pl_data["tracks"]):
                row = Button(
                    text=f"{tr['title']}  •  {tr['artist']}  ({tr['duration']})",
                    size_hint_y=None,
                    height=60,
                    font_size="13sp",
                    background_normal="",
                    background_color=(0.11, 0.12, 0.17, 1),
                    color=(0.95, 0.96, 1, 1),
                    halign="left",
                    padding=[12, 8]
                )
                row.bind(size=row.setter("text_size"))
                row.bind(on_press=lambda inst, p=pl_name, i=idx: self.play_track(p, i))
                self.explore_list.add_widget(row)

    def _run_online_search(self):
        q = self.search_box.text.strip()
        if not q:
            return
        self.explore_status.text = f"'{q}' search ho raha hai..."
        threading.Thread(target=self._search_worker, args=(q,), daemon=True).start()

    def _search_worker(self, q):
        opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": "in_playlist",
            "skip_download": True,
            "socket_timeout": 10,
            "retries": 1,
            "noplaylist": True,
            "extractor_args": {"youtube": {"player_client": ["android", "web_safari"]}},
        }
        items = []
        err = None
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(f"ytsearch8:{q}", download=False)
                for e in (info.get("entries") or []):
                    if not e:
                        continue
                    vid = e.get("id")
                    url = e.get("webpage_url") or (f"https://www.youtube.com/watch?v={vid}" if vid else None)
                    if url:
                        items.append({
                            "title": e.get("title") or "Unknown Track",
                            "artist": q,
                            "query": url,
                            "duration": "LIVE",
                            "lyrics": f"Playing online stream:\n{e.get('title') or q}"
                        })
        except Exception as exc:
            err = str(exc)
        Clock.schedule_once(lambda dt: self._render_search_results(items, err))

    def _render_search_results(self, items, err):
        self.explore_list.clear_widgets()
        if err:
            self.explore_status.text = f"Search error: {err[:75]}"
            return
        self.search_results = items
        self.explore_status.text = f"{len(items)} gaane mile — tap karke play karein"
        for idx, tr in enumerate(items):
            row = Button(
                text=f"{idx + 1}. {tr['title'][:46]}",
                size_hint_y=None,
                height=62,
                font_size="12sp",
                background_normal="",
                background_color=(0.11, 0.13, 0.19, 1),
                color=(0.95, 0.96, 1, 1),
                halign="left",
                padding=[12, 8]
            )
            row.bind(size=row.setter("text_size"))
            row.bind(on_press=lambda inst, i=idx: self.play_track("Search Results", i))
            self.explore_list.add_widget(row)

    def _build_playlist_detail(self):
        pl = PLAYLISTS[self.current_playlist_name]
        root = BoxLayout(orientation="vertical", spacing=8, size_hint=(1, 1), pos_hint={"x": 0, "y": 0})

        art_box = DarkCard(orientation="vertical", size_hint=(1, 0.32), bg=pl["accent"], rad=20.0, padding=14)
        art_box.add_widget(Label(text=self.current_playlist_name, font_size="22sp", bold=True, color=(1, 1, 1, 1)))
        art_box.add_widget(Label(text=pl["creator"], font_size="13sp", color=(0.95, 0.95, 0.98, 1)))
        root.add_widget(art_box)

        act_row = BoxLayout(size_hint=(1, 0.09), spacing=10)
        play_all = Button(
            text="PLAY PLAYLIST",
            size_hint=(0.75, 1),
            font_size="13sp",
            bold=True,
            background_normal="",
            background_color=(0.20, 0.78, 0.72, 1),
            color=(0.05, 0.07, 0.09, 1)
        )
        play_all.bind(on_press=lambda inst: self.play_track(self.current_playlist_name, 0))

        ly_btn = Button(
            text="LYRICS",
            size_hint=(0.25, 1),
            font_size="11sp",
            bold=True,
            background_normal="",
            background_color=(0.15, 0.17, 0.23, 1)
        )
        ly_btn.bind(on_press=lambda inst: self.show_screen("lyrics"))
        act_row.add_widget(play_all)
        act_row.add_widget(ly_btn)
        root.add_widget(act_row)

        sc = ScrollView(size_hint=(1, 0.59))
        grid = GridLayout(cols=1, spacing=7, size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))
        for idx, tr in enumerate(pl["tracks"]):
            is_cur = idx == self.current_track_idx
            b = Button(
                text=f"{idx + 1}. {tr['title']}  —  {tr['artist']}   {tr['duration']}",
                size_hint_y=None,
                height=62,
                font_size="12sp",
                background_normal="",
                background_color=(0.18, 0.30, 0.38, 1) if is_cur else (0.11, 0.12, 0.17, 1),
                color=(1, 1, 1, 1),
                halign="left",
                padding=[12, 8]
            )
            b.bind(size=b.setter("text_size"))
            b.bind(on_press=lambda inst, i=idx: self.play_track(self.current_playlist_name, i))
            grid.add_widget(b)
        sc.add_widget(grid)
        root.add_widget(sc)
        return root

    def _build_player_screen(self):
        tr = self._current_track()
        accent = PLAYLISTS.get(self.current_playlist_name, {}).get("accent", (0.20, 0.72, 0.68, 1))
        root = BoxLayout(orientation="vertical", spacing=8, size_hint=(1, 1), pos_hint={"x": 0, "y": 0})

        cover = DarkCard(orientation="vertical", size_hint=(1, 0.40), bg=accent, rad=22.0, padding=14)
        cover.add_widget(Label(text=tr["title"], font_size="22sp", bold=True, color=(1, 1, 1, 1)))
        cover.add_widget(Label(text=f"{tr['artist']}  •  {self.current_playlist_name}", font_size="13sp", color=(0.95, 0.96, 1, 1)))
        root.add_widget(cover)

        self.player_status_lbl = Label(
            text="Playing" if self.is_playing else "Ready",
            font_size="12sp",
            color=(0.75, 0.85, 0.98, 1),
            size_hint=(1, 0.05)
        )
        root.add_widget(self.player_status_lbl)

        self.seek_bar = Slider(min=0, max=100, value=0, size_hint=(1, 0.07))
        self.seek_bar.bind(on_touch_down=self._seek_down, on_touch_up=self._seek_up)
        root.add_widget(self.seek_bar)

        t_row = BoxLayout(size_hint=(1, 0.05))
        self.cur_time_lbl = _left_label("00:00", font_size="11sp", color=(0.72, 0.76, 0.85, 1), size_hint=(0.5, 1))
        self.dur_time_lbl = Label(text=tr["duration"], font_size="11sp", color=(0.72, 0.76, 0.85, 1), halign="right", size_hint=(0.5, 1))
        self.dur_time_lbl.bind(size=self.dur_time_lbl.setter("text_size"))
        t_row.add_widget(self.cur_time_lbl)
        t_row.add_widget(self.dur_time_lbl)
        root.add_widget(t_row)

        ctrl = BoxLayout(size_hint=(1, 0.14), spacing=8)
        sh_b = Button(text="⇄", font_size="17sp", size_hint=(0.16, 1), background_normal="", background_color=(0.15, 0.17, 0.23, 1))
        sh_b.bind(on_press=lambda inst: self._toggle_shuffle())

        pv_b = Button(text="|<", font_size="18sp", bold=True, size_hint=(0.20, 1), background_normal="", background_color=(0.16, 0.18, 0.25, 1))
        pv_b.bind(on_press=lambda inst: self._step_track(-1))

        self.main_play_btn = Button(
            text="❚❚" if self.is_playing else "▶",
            font_size="22sp",
            bold=True,
            size_hint=(0.28, 1),
            background_normal="",
            background_color=(0.95, 0.45, 0.25, 1),
            color=(1, 1, 1, 1)
        )
        self.main_play_btn.bind(on_press=lambda inst: self.toggle_play())

        nx_b = Button(text=">|", font_size="18sp", bold=True, size_hint=(0.20, 1), background_normal="", background_color=(0.16, 0.18, 0.25, 1))
        nx_b.bind(on_press=lambda inst: self._step_track(1))

        rp_b = Button(text="↻", font_size="17sp", size_hint=(0.16, 1), background_normal="", background_color=(0.15, 0.17, 0.23, 1))
        rp_b.bind(on_press=lambda inst: self._toggle_repeat())

        ctrl.add_widget(sh_b)
        ctrl.add_widget(pv_b)
        ctrl.add_widget(self.main_play_btn)
        ctrl.add_widget(nx_b)
        ctrl.add_widget(rp_b)
        root.add_widget(ctrl)

        chips = BoxLayout(size_hint=(1, 0.08), spacing=10)
        ly_b = Button(text="Lyrics", font_size="12sp", bold=True, background_normal="", background_color=(0.20, 0.22, 0.30, 1))
        ly_b.bind(on_press=lambda inst: self.show_screen("lyrics"))
        pl_b = Button(text="Explore", font_size="12sp", bold=True, background_normal="", background_color=(0.20, 0.22, 0.30, 1))
        pl_b.bind(on_press=lambda inst: self.show_screen("explore"))
        chips.add_widget(ly_b)
        chips.add_widget(pl_b)
        root.add_widget(chips)

        vol_row = BoxLayout(size_hint=(1, 0.08), spacing=8)
        vol_row.add_widget(_left_label("VOL", font_size="11sp", bold=True, color=(0.75, 0.80, 0.90, 1), size_hint=(0.15, 1)))
        vol_sl = Slider(min=0, max=1, value=0.85, size_hint=(0.85, 1))
        vol_sl.bind(value=self._set_volume)
        vol_row.add_widget(vol_sl)
        root.add_widget(vol_row)

        root.add_widget(_left_label("Online Stream Active (yt-dlp + MediaPlayer)", font_size="11sp", color=(0.60, 0.68, 0.80, 1), size_hint=(1, 0.08)))
        return root

    def _build_lyrics_screen(self):
        tr = self._current_track()
        root = BoxLayout(orientation="vertical", spacing=10, size_hint=(1, 1), pos_hint={"x": 0, "y": 0})
        root.add_widget(Label(text=f"{tr['title']}  —  {tr['artist']}", font_size="15sp", bold=True, color=(0.95, 0.48, 0.28, 1), size_hint=(1, 0.10)))
        card = DarkCard(orientation="vertical", size_hint=(1, 0.74), bg=(0.09, 0.11, 0.15, 1), rad=20.0, padding=16)
        lbl = Label(text=tr["lyrics"], font_size="18sp", bold=True, color=(0.96, 0.98, 1, 1), halign="center", valign="middle")
        lbl.bind(size=lbl.setter("text_size"))
        card.add_widget(lbl)
        root.add_widget(card)
        back_p = Button(text="BACK TO PLAYER", size_hint=(1, 0.10), font_size="12sp", bold=True, background_normal="", background_color=(0.95, 0.45, 0.25, 1))
        back_p.bind(on_press=lambda inst: self.show_screen("player"))
        root.add_widget(back_p)
        return root

    def _resolve_stream_url(self, q):
        if q in self.stream_cache:
            return self.stream_cache[q]
        target = q if q.startswith("http") else f"ytsearch1:{q}"
        opts = {
            "quiet": True,
            "no_warnings": True,
            "format": "bestaudio[ext=m4a]/bestaudio/best",
            "socket_timeout": 12,
            "retries": 1,
            "noplaylist": True,
            "extractor_args": {"youtube": {"player_client": ["android", "web_safari"]}},
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(target, download=False)
            if not info:
                return None
            if "entries" in info and info["entries"]:
                info = info["entries"][0]
            url = info.get("url") if info else None
            if url:
                self.stream_cache[q] = url
            return url

    def play_track(self, pl_name, idx):
        self.current_playlist_name = pl_name
        self.current_track_idx = idx
        tr = self._current_track()
        self.show_screen("player")
        if self.player_status_lbl:
            self.player_status_lbl.text = f"Loading: {tr['title'][:36]}..."
        threading.Thread(target=self._play_worker, args=(tr,), daemon=True).start()

    def _play_worker(self, tr):
        try:
            url = self._resolve_stream_url(tr["query"])
            if not url:
                Clock.schedule_once(lambda dt: self._set_player_status("Stream URL nahi mila"))
                return
            Clock.schedule_once(lambda dt: self._start_media(url))
        except Exception as e:
            Clock.schedule_once(lambda dt: self._set_player_status(f"Error: {str(e)[:70]}"))

    def _start_media(self, url):
        if platform != "android" or self.player is None:
            self._set_player_status("Android MediaPlayer unavailable")
            return
        try:
            self.player.reset()
            self.player.setAudioStreamType(AudioManager.STREAM_MUSIC)
            self.player.setDataSource(url)
            self.player.prepare()
            self.player.start()
            self.is_playing = True
            self.is_paused = False
            if self.main_play_btn:
                self.main_play_btn.text = "❚❚"
            self._set_player_status("Playing")
        except Exception as e:
            self.is_playing = False
            if self.main_play_btn:
                self.main_play_btn.text = "▶"
            self._set_player_status(f"Play error: {str(e)[:70]}")

    def _set_player_status(self, msg):
        if self.player_status_lbl:
            self.player_status_lbl.text = msg

    def toggle_play(self):
        if platform != "android" or self.player is None:
            return
        try:
            if self.player.isPlaying():
                self.player.pause()
                self.is_paused = True
                self.is_playing = False
                if self.main_play_btn:
                    self.main_play_btn.text = "▶"
                self._set_player_status("Paused")
            elif self.is_paused:
                self.player.start()
                self.is_paused = False
                self.is_playing = True
                if self.main_play_btn:
                    self.main_play_btn.text = "❚❚"
                self._set_player_status("Playing")
            else:
                self.play_track(self.current_playlist_name, self.current_track_idx)
        except Exception:
            pass

    def _step_track(self, delta):
        tracks = self.search_results if self.current_playlist_name == "Search Results" else PLAYLISTS[self.current_playlist_name]["tracks"]
        if not tracks:
            return
        nxt = (self.current_track_idx + delta) % len(tracks)
        self.play_track(self.current_playlist_name, nxt)

    def _set_volume(self, inst, val):
        if platform == "android" and self.player is not None:
            try:
                v = float(val)
                self.player.setVolume(v, v)
            except Exception:
                pass

    def _seek_down(self, inst, touch):
        if inst.collide_point(*touch.pos):
            self.is_seeking = True

    def _seek_up(self, inst, touch):
        if self.is_seeking and inst.collide_point(*touch.pos):
            self.is_seeking = False
            if platform == "android" and self.player is not None:
                try:
                    dur = self.player.getDuration()
                    if dur > 0:
                        self.player.seekTo(int((inst.value / 100.0) * dur))
                except Exception:
                    pass

    def _tick_progress(self, dt):
        if platform != "android" or self.player is None:
            return
        try:
            if self.player.isPlaying():
                pos = self.player.getCurrentPosition()
                dur = self.player.getDuration()
                if dur > 0:
                    if self.cur_time_lbl:
                        self.cur_time_lbl.text = _fmt_ms(pos)
                    if self.dur_time_lbl:
                        self.dur_time_lbl.text = _fmt_ms(dur)
                    if self.seek_bar and not self.is_seeking:
                        self.seek_bar.value = (pos / dur) * 100.0
            elif not self.is_paused and self.is_playing:
                dur = self.player.getDuration()
                pos = self.player.getCurrentPosition()
                if dur > 0 and pos >= dur - 1200:
                    if self.repeat_on:
                        self.play_track(self.current_playlist_name, self.current_track_idx)
                    else:
                        self._step_track(1)
        except Exception:
            pass

    def _toggle_shuffle(self):
        self.shuffle_on = not self.shuffle_on

    def _toggle_repeat(self):
        self.repeat_on = not self.repeat_on


class HarmonyLiveApp(App):
    def build(self):
        return HarmonyLivePlayer()


if __name__ == "__main__":
    HarmonyLiveApp().run()
