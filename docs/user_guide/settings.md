# User settings

 * [Overview](#overview)
 * [Showing and hiding tracks](#showing-and-hiding-tracks)
 * [Reordering tracks](#reordering-tracks)
 * [Collapsing tracks and changing track height](#collapsing-tracks-and-changing-track-heights)
 * [Selecting multiple annotations](#selecting-multiple-annotations) 
 * [Navigating to highlights](#navigating-to-highlights)
 * [Highlight tracks by annotation](#highlight-tracks-by-annotation)
 * [Add or remove a sample](#add-or-remove-a-sample)
 * [Save and restore a layout](#save-and-restore-a-layout)

## Overview

User settings can be configured in two locations. In the settings menu (cog wheel up to the right) and the track settings (click the track name).

Opening settings and track settings.

![Settings menus](https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/settings_gifs/settings_menues.gif)

## Showing and hiding tracks

Tracks can be hidden through the track menu and in the settings menu. They can be shown again through the settings menu.

![Hide and show tracks](https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/settings_gifs/hide_and_show.gif)

## Reordering tracks

Tracks can be reordered by dragging in the left Y-axis area (gray boxes). They can also be reordered by clicking the arrow buttons in the settings page.

![Moving tracks](https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/settings_gifs/moving_tracks.gif)

## Collapsing tracks and changing track heights

Dot tracks have one height for when collapsed and one for when expanded. 

When band tracks are expanded, they will expand as much as needed to contain all layers of bands.

![Collapse tracks change heights](https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/settings_gifs/collapsing_tracks_changing_heights.gif)

## Selecting multiple annotations

Multiple annotations can be selected.

![Multiple annotations](https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/settings_gifs/multiple_annotations.gif)

## Navigating to highlights

Highlights can be added in the marker mode, toggled using the pencil button at the top (shortcut: M).

When added, they can quickly be navigated to using the arrow button next to the highlight in the settings menu.

![Navigate to highlights](https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/settings_gifs/navigate_to_highlights.gif)

## Highlight tracks by annotation

An annotation can be selected as a highlight, coloring corresponding ranges for other tracks.

![Highlight tracks by annotation](https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/settings_gifs/highlight_tracks_on_annotation.gif)

## Add or remove a sample

Samples can be added and removed from the track view. Adding a new track will create new coverage and BAF tracks (and optionally variant and sample annotation tracks if available). These tracks are added at the bottom of the track list.

Removing a sample will remove all related tracks.

![Add or remove a sample](https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/settings_gifs/add_and_remove_samples.gif)

## Save and restore a layout

In **Settings → User profile**, check **Current profile key** to see which
layout applies. Gens groups layouts by the combination of sample types in the
viewer. For example, a tumor-only view and a tumor/normal view use different
profiles.

- **Export profile settings** downloads the current settings as a JSON file.
- **Import profile settings** applies settings from an exported JSON file.
- **Reset profile** restores the administrator's default for the current
  profile when one is configured, or the built-in layout otherwise.

