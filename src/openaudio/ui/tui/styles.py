"""Shared appearance for the Textual interface."""

BANNER_BLOCK = """
 ▒█████   ██▓███  ▓█████  ███▄    █  ▄▄▄       █    ██ ▓█████▄  ██▓ ▒█████  
▒██▒  ██▒▓██░  ██▒▓█   ▀  ██ ▀█   █ ▒████▄     ██  ▓██▒▒██▀ ██▌▓██▒▒██▒  ██▒
▒██░  ██▒▓██░ ██▓▒▒███   ▓██  ▀█ ██▒▒██  ▀█▄  ▓██  ▒██░░██   █▌▒██▒▒██░  ██▒
▒██   ██░▒██▄█▓▒ ▒▒▓█  ▄ ▓██▒  ▐▌██▒░██▄▄▄▄██ ▓▓█  ░██░░▓█▄   ▌░██░▒██   ██░
░ ████▓▒░▒██▒ ░  ░░▒████▒▒██░   ▓██░ ▓█   ▓██▒▒▒█████▓ ░▒████▓ ░██░░ ████▓▒░
░ ▒░▒░▒░ ▒▓▒░ ░  ░░░ ▒░ ░░ ▒░   ▒ ▒  ▒▒   ▓▒█░░▒▓▒ ▒ ▒  ▒▒▓  ▒ ░▓  ░ ▒░▒░▒░ 
  ░ ▒ ▒░ ░▒ ░      ░ ░  ░░ ░░   ░ ▒░  ▒   ▒▒ ░░░▒░ ░ ░  ░ ▒  ▒  ▒ ░  ░ ▒ ▒░ 
░ ░ ░ ▒  ░░          ░      ░   ░ ░   ░   ▒    ░░░ ░ ░  ░ ░  ░  ▒ ░░ ░ ░ ▒  
    ░ ░              ░  ░         ░       ░  ░   ░        ░     ░      ░ ░  
                                                        ░                   
"""

CSS = """
    Screen {
        background: #000000;
        color: #ffffff;
        align: center top;
        overflow-x: auto;
    }

    * {
        scrollbar-background: #000000;
        scrollbar-background-hover: #000000;
        scrollbar-background-active: #000000;
        scrollbar-color: #666666;
        scrollbar-color-hover: #aaaaaa;
        scrollbar-color-active: #ffffff;
        scrollbar-size-vertical: 1;
        scrollbar-size-horizontal: 1;
    }

    Header {
        background: #000000;
        color: #ffffff;
        text-style: bold;
        border-bottom: solid #333333;
        height: 1;
    }

    Footer {
        background: #000000;
        color: #666666;
        border-top: solid #333333;
        height: 1;
    }

    
    .top-tab-bar {
        align: center middle;
        height: 5;
        min-height: 5;
        max-height: 5;
        width: 100%;
        padding: 0 1;
        background: #000000;
        border-bottom: solid #333333;
    }

    .tab-btn {
        width: 1fr;
        max-width: 30;
        min-width: 0;
        height: 3;
        min-height: 3;
        max-height: 3;
        margin: 0 1;
        padding: 0 1;
        background: #000000;
        color: #737373;
        border: solid #333333;
        text-style: bold;
        text-align: center;
        text-wrap: nowrap;
        text-overflow: ellipsis;
    }

    .tab-btn:hover {
        border: solid #737373;
        color: #ffffff;
        background: #111111;
    }

    .tab-btn:focus {
        border: solid #ffffff;
        color: #ffffff;
        background: #222222;
    }

    .tab-btn-active {
        width: 1fr;
        max-width: 30;
        min-width: 0;
        height: 3;
        min-height: 3;
        max-height: 3;
        margin: 0 1;
        padding: 0 1;
        background: #ffffff;
        color: #000000;
        border: solid #ffffff;
        text-style: bold;
        text-align: center;
        text-wrap: nowrap;
        text-overflow: ellipsis;
    }

    .tab-btn-active:hover {
        background: #d4d4d4;
        border: solid #ffffff;
        color: #000000;
    }

    .tab-btn-active:focus {
        background: #ffffff;
        border: solid #ffffff;
        color: #000000;
        text-style: bold;
    }

    
    .tab-pane-view {
        align: center top;
        width: 100%;
        height: 1fr;
        padding: 1 2 2 2;
        overflow-y: auto;
    }

    .banner-text {
        text-align: center;
        color: #ffffff;
        text-style: bold;
        margin-top: 1;
        margin-bottom: 2;
        width: auto;
        height: auto;
    }

    .section-header {
        text-align: center;
        color: #ffffff;
        text-style: bold;
        margin-top: 0;
        margin-bottom: 2;
        width: 100%;
    }

    .center-input {
        border: solid #333333;
        background: #000000;
        color: #ffffff;
        width: 1fr;
        max-width: 78;
        text-align: center;
        margin-top: 1;
        margin-bottom: 1;
    }

    .center-input:focus {
        border: solid #ffffff;
        background: #0a0a0a;
    }

    .settings-input {
        border: solid #333333;
        background: #000000;
        color: #ffffff;
        width: 1fr;
        max-width: 70;
        text-align: center;
        margin-top: 0;
        margin-bottom: 1;
    }

    .settings-input:focus {
        border: solid #ffffff;
        background: #0a0a0a;
    }

    
    .btn-row {
        align: center middle;
        width: 100%;
        height: 4;
        margin: 1 0;
    }

    .btn-primary {
        border: solid #ffffff;
        background: #ffffff;
        color: #000000;
        margin: 0 2;
        padding: 0 2;
        text-style: bold;
        min-width: 22;
        text-align: center;
    }

    .btn-primary:hover {
        background: #d4d4d4;
        border: solid #ffffff;
        color: #000000;
        text-style: bold;
    }

    .btn-primary:focus {
        background: #ffffff;
        border: solid #ffffff;
        color: #000000;
        text-style: bold;
    }

    .btn-secondary {
        border: solid #333333;
        background: #000000;
        color: #ffffff;
        margin: 0 2;
        padding: 0 2;
        text-style: bold;
        min-width: 16;
        text-align: center;
    }

    .btn-secondary:hover {
        border: solid #666666;
        background: #111111;
        color: #ffffff;
    }

    .btn-secondary:focus {
        border: solid #ffffff;
        color: #ffffff;
        background: #222222;
    }

    .download-entry {
        width: 100%;
    }

    .download-actions,
    .download-controls {
        width: 100%;
        max-width: 78;
        height: 3;
        margin: 1 0;
        align: center middle;
    }

    .download-actions Button,
    .download-controls Button {
        width: 1fr;
        min-width: 0;
        margin: 0 1;
        padding: 0 1;
    }

    
    .monitor-card {
        border: solid #ffffff;
        background: #000000;
        padding: 0 3;
        width: 1fr;
        max-width: 78;
        height: auto;
        margin: 1 0;
        align: center middle;
    }

    .monitor-top {
        align: center middle;
        width: 100%;
        height: 1;
        margin-bottom: 1;
    }

    .activity-indicator {
        color: #7dd3fc;
        text-style: bold;
        text-align: left;
        width: 1fr;
    }

    .monitor-counter {
        color: #8a8a8a;
        text-align: right;
        width: auto;
    }

    .monitor-header {
        color: #ffffff;
        text-style: bold;
        text-align: center;
        width: 100%;
        margin-bottom: 0;
    }

    .monitor-track {
        color: #ffffff;
        text-align: center;
        width: 100%;
        margin-bottom: 1;
    }

    .monitor-metrics {
        color: #888888;
        text-align: center;
        width: 100%;
        margin-top: 1;
    }

    .monitor-bar {
        margin: 0 0 1 0;
        width: 1fr;
    }

    .progress-row {
        align: center middle;
        width: 100%;
        height: 1;
        margin-bottom: 1;
    }

    .progress-label {
        color: #8a8a8a;
        width: 9;
        text-align: left;
    }

    .progress-percent {
        color: #ffffff;
        text-style: bold;
        width: 6;
        text-align: right;
    }

    .progress-meta {
        align: center middle;
        width: 100%;
        height: 1;
        margin-bottom: 1;
    }

    .meta-item {
        color: #8a8a8a;
        width: 1fr;
        text-align: center;
    }

    .batch-label {
        color: #8a8a8a;
        text-align: center;
        width: 100%;
        margin-bottom: 0;
    }

    
    .search-table {
        border: solid #333333;
        background: #000000;
        width: 1fr;
        max-width: 78;
        height: 1fr;
        min-height: 3;
        max-height: 14;
    }

    .search-table-container {
        width: 100%;
        height: 1fr;
        min-height: 3;
        max-height: 14;
        margin: 1 0;
    }

    .search-table:focus {
        border: solid #ffffff;
    }

    .library-status {
        width: 100%;
        text-align: center;
        color: #8a8a8a;
        margin: 0 0 1 0;
    }

    .library-status-error {
        color: #f87171;
    }

    .library-table {
        border: solid #333333;
        background: #000000;
        width: 1fr;
        max-width: 100;
        height: 1fr;
        min-height: 3;
        max-height: 16;
    }

    .library-playlists-open .library-table {
        max-height: 10;
    }

    .library-playlists-open .library-search-input,
    .library-playlists-open .library-action-stack,
    .library-playlists-open .library-playlist-stack {
        margin: 0;
    }

    .library-table:focus {
        border: solid #ffffff;
    }

    .library-section-header {
        margin-bottom: 0;
    }

    .library-search-input {
        margin: 1 0;
    }

    .library-table-container {
        margin: 0;
        max-height: 12;
    }

    .library-action-stack {
        width: 100%;
        max-width: 100;
        height: 3;
        margin: 1 0;
        align: center middle;
    }

    .library-action-stack Button {
        width: 1fr;
        min-width: 0;
        margin: 0 2;
        padding: 0 1;
        text-wrap: nowrap;
        text-overflow: ellipsis;
    }

    .library-playlist-stack {
        width: 100%;
        max-width: 78;
        height: auto;
        margin: 1 0;
        align: center middle;
    }

    .library-playlist-row {
        width: 100%;
        max-width: 78;
        height: 3;
        margin: 0 0 1 0;
        align: center middle;
    }

    .library-playlist-input,
    .library-playlist-select {
        width: 1fr;
        min-width: 8;
        margin: 0 2;
    }

    .library-playlist-row Button {
        width: 16;
        min-width: 12;
        margin: 0 2;
    }

    .search-status {
        text-align: center;
        width: 100%;
        height: 1;
        margin-bottom: 1;
    }

    .search-status-idle {
        color: #666666;
    }

    .search-status-busy {
        color: #fbbf24;
        text-style: bold;
    }

    .search-status-ok {
        color: #4ade80;
    }

    .search-status-error {
        color: #f87171;
    }

    .search-actions {
        align: center middle;
        height: 3;
        min-height: 3;
        max-height: 3;
        margin: 0;
    }

    .search-actions Button {
        width: auto;
        min-width: 8;
        margin: 0 1;
        padding: 0 1;
        text-wrap: nowrap;
        text-overflow: ellipsis;
    }

    .compact-ui .search-actions Button {
        min-width: 0;
        padding: 0;
    }

    .stream-card {
        border: solid #333333;
        background: #000000;
        padding: 1 2;
        width: 1fr;
        max-width: 78;
        /* The card is its own scroll viewport so its border stays on screen
           when the lyrics expand on a short terminal. If the card grew with
           its content, the pane would scroll it and cut the frame open. */
        height: auto;
        max-height: 100%;
        margin: 0 0 1 0;
        scrollbar-size-vertical: 1;
    }

    .stream-input {
        border: solid #333333;
        background: #000000;
        color: #ffffff;
        width: 1fr;
        max-width: 72;
        margin: 1 0;
    }

    .stream-row {
        align: center middle;
        width: 100%;
        height: 4;
        margin: 1 0;
    }

    .stream-action {
        width: 1fr;
        min-width: 8;
        margin: 0 1;
        padding: 0 1;
        text-style: bold;
    }

    .stream-seek-bar {
        width: 100%;
        height: 1;
        margin: 1 0 0 0;
    }

    .stream-art-wrap {
        width: 100%;
        height: auto;
        margin: 1 0 0 0;
    }

    .stream-art {
        width: auto;
        height: auto;
        padding: 0;
    }

    .stream-title {
        width: 100%;
        text-align: center;
        text-style: bold;
        color: #ffffff;
        margin: 1 0 0 0;
    }

    .stream-artist {
        width: 100%;
        text-align: center;
        color: #b5b5b5;
    }

    .stream-album {
        width: 100%;
        text-align: center;
        color: #6f6f6f;
    }

    .stream-seek-bar:focus {
        text-style: bold;
    }

    .stream-time {
        width: 100%;
        color: #8a8a8a;
        text-align: center;
    }

    .stream-status {
        width: 100%;
        text-align: center;
        margin-top: 1;
    }

    .stream-status-idle {
        color: #666666;
    }

    .stream-status-busy {
        color: #fbbf24;
        text-style: bold;
    }

    .stream-status-ok {
        color: #4ade80;
    }

    .stream-status-error {
        color: #f87171;
    }

    .stream-lyrics-preview {
        width: 100%;
        height: 3;
        min-height: 3;
        max-height: 3;
        margin: 1 0 0 0;
        text-align: center;
        text-wrap: nowrap;
        text-overflow: ellipsis;
    }

    .stream-lyrics-toggle {
        width: 100%;
        height: 1;
        min-height: 1;
        max-height: 1;
        padding: 0;
        margin: 1 0 0 0;
        border: none;
        background: transparent;
        color: #8a8a8a;
        text-style: none;
    }

    .stream-lyrics-toggle:hover,
    .stream-lyrics-toggle:focus {
        border: none;
        background: transparent;
        color: #ffffff;
        text-style: bold;
    }

    .stream-lyrics-full {
        width: 100%;
        height: auto;
        min-height: 3;
        max-height: 14;
        margin: 1 0 0 0;
        padding: 0;
        background: #000000;
        border-top: solid #1a1a1a;
        scrollbar-size-vertical: 1;
    }

    .lyric-line {
        width: 100%;
        height: auto;
        padding: 0 1;
        color: #5c5c5c;
        text-align: center;
    }

    .lyric-line-active {
        color: #ffffff;
        text-style: bold;
    }

    .settings-card {
        border: solid #333333;
        background: #000000;
        padding: 0 2;
        width: 1fr;
        max-width: 78;
        /* The card scrolls its own content (like the Stream card) so SAVE and
           the About section stay reachable on short terminals instead of
           being clipped below the screen. */
        height: auto;
        max-height: 100%;
        margin: 0 0 1 0;
        align: center middle;
        scrollbar-size-vertical: 1;
    }

    .settings-subheader {
        color: #ffffff;
        text-style: bold;
        text-align: center;
        width: 100%;
        margin-top: 1;
        margin-bottom: 1;
    }

    .settings-help {
        color: #8a8a8a;
        text-align: center;
        width: 100%;
        margin-top: 1;
        margin-bottom: 0;
    }

    .toggle-row {
        align: center middle;
        width: 100%;
        height: 4;
        margin-bottom: 1;
    }

    .toggle-btn {
        border: solid #333333;
        background: #000000;
        color: #737373;
        margin: 0 1;
        padding: 0 1;
        text-style: bold;
        min-width: 12;
        width: 1fr;
        text-align: center;
        text-wrap: nowrap;
        text-overflow: ellipsis;
    }

    .toggle-btn:hover {
        border: solid #666666;
        color: #ffffff;
    }

    .toggle-btn:focus {
        border: solid #ffffff;
        color: #ffffff;
        background: #222222;
    }

    .toggle-btn-active {
        border: solid #ffffff;
        background: #ffffff;
        color: #000000;
        margin: 0 1;
        padding: 0 1;
        text-style: bold;
        min-width: 12;
        width: 1fr;
        text-align: center;
        text-wrap: nowrap;
        text-overflow: ellipsis;
    }

    .toggle-btn-active:hover {
        background: #d4d4d4;
        color: #000000;
    }

    .toggle-btn-active:focus {
        background: #ffffff;
        border: solid #ffffff;
        color: #000000;
        text-style: bold;
    }

    .toggle-row Button {
        min-width: 0;
        margin: 0 1;
        padding: 0;
    }

    .compact-ui .toggle-row Button {
        margin: 0;
    }

    .settings-status {
        color: #4ade80;
        text-align: center;
        width: 100%;
        text-style: bold;
        margin-top: 1;
    }

    .settings-status-pending {
        color: #fbbf24;
    }

    .settings-status-error {
        color: #f87171;
    }

    .settings-about {
        width: 100%;
        height: auto;
        border-top: solid #1a1a1a;
        margin-top: 1;
        padding-top: 1;
    }

    .about-version {
        color: #ffffff;
        text-align: center;
        width: 100%;
        text-style: bold;
    }

    .about-copyright {
        color: #8a8a8a;
        text-align: center;
        width: 100%;
        margin-top: 0;
        margin-bottom: 1;
    }

    .about-row {
        align: center middle;
        width: 100%;
        height: 3;
        margin: 0;
    }

    .about-link-btn {
        border: solid #333333;
        background: #000000;
        color: #ffffff;
        margin: 0 1;
        padding: 0 1;
        text-style: bold;
        min-width: 10;
        width: 1fr;
        text-align: center;
        text-wrap: nowrap;
        text-overflow: ellipsis;
    }

    .about-link-btn:hover {
        border: solid #666666;
        background: #111111;
        color: #ffffff;
    }

    .about-link-btn:focus {
        border: solid #ffffff;
        background: #222222;
        color: #ffffff;
    }

    #section-bitrate {
        height: auto;
        width: 100%;
    }

    .hidden {
        display: none;
    }

    ProgressBar {
        margin: 0;
    }

    Bar > .bar--bar {
        color: #ffffff;
        background: #222222;
    }

    Bar > .bar--complete {
        color: #ffffff;
    }
"""
