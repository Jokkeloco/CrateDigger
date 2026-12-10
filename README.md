Rocky Fotesen // Crate Digger is a Windows desktop audio crate organizer and dual-deck DJ playback workspace built with Python, CustomTkinter, Tkinter, SQLite, Pygame, and Librosa/SoundFile. It indexes local music libraries and caches thumbnails, BPM/harmonic key analysis, waveform peaks, ratings, favorites, and session notes locally while keeping source music files and folders safe from unintended modification.


Key Features & Current Capabilities


1. Library Indexing, Folder Watching & Cache Management

SQLite Library Backend (library.db): Indexes root music folders, albums, and tracks with WAL mode and indexed lookups for fast filtering and sorting across large libraries.

Two-Phase Tag & Cover Scanner: Discovers supported audio files (.mp3, .flac, .aiff, .aif, .wav), reads ID3/Vorbis/RIFF tags without altering source files, and generates cached cover thumbnails in the cache directory.

Real-Time Folder Change Watcher: Monitors configured music folders on Windows and debounces directory updates so added, modified, or removed tracks and albums update cleanly.

Configurable Cache & First-Run Setup: Includes a first-run cache setup dialog and cache directory switcher/migration support so database files, thumbnails, waveforms, and JSON caches live in your chosen cache location rather than inside music folders.

Read-Only Health & Integrity Check: Verifies indexed audio files against disk presence and read-only status, with an option to prune missing tracks from the database.


2. Browsing, Filtering, Sorting & Crate Discovery

Multiple Library Views: Switch between Albums, All Tracks, Session Set, Favorites, Playlists, as well as Album Detail and Artist Discography views.

Search, Sorting & Quick Navigation: Filter by artist, song, album, Camelot key, or BPM; sort tracks and albums; jump to letters in the album grid (A–Z); adjust album cover or track row sizing; and use Dig in the Crates! (R) to load and play a random album.

Track Selection & Playlists: Select individual or all matching tracks, create/delete playlists, add or remove tracks, and export playlists as .zip archives without touching original audio files.


3. On-Demand Key & BPM Analysis

Multi-Core DSP Analyzer: Runs BPM and harmonic key (musical key + Camelot wheel code and distance) analysis on demand across worker processes when requested, persisting results to SQLite and the analysis cache.

Clean Cancellation & State Recovery: Canceling an active analysis stops worker processes safely, preserves already-completed results, and resets UI state without interrupting active audio playback.


4. Dual-Deck Playback, Waveform Scrubber & Stage View

Dual-Deck Playback Engine: Supports sequential (SEQ), Shuffle, and Harmonic playback modes, configurable crossfade blending (BLEND), volume control, background standby pre-buffering, and keyboard shortcuts (Space, Left/Right seek nudges, F11/Esc).

Interactive Mirrored Waveform: Renders cached/computed waveform peaks with hover timestamp preview and click/drag seeking, plus a Next Up preview with cover art hover preview and skip/back controls.

Now Playing Metadata, Ratings, Favorites & ID3 Editing: Displays track/artist/album details with clickable navigation, 5-star track ratings, favorites toggling, playlist quick-add, single-track and batch album ID3 tag editing, and a Stage View fullscreen overlay.



Recent Cleanup & Stability Improvements

Removed unused theme/backdrop stub methods and restored hex color interpolation for smooth status bar fade-outs.

Consolidated shared ID3 tag editor dialog layout and centering logic for track and batch album tag editors.

Centralized thumbnail and hover/dropup cache invalidation and added shutdown timer cancellation on close.

Fixed a NoneType error when terminating worker processes during analysis cancellation and ensured UI analysis state always resets cleanly.
