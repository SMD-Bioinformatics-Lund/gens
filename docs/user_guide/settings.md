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

Click the cog at the top right to open **Settings**. Click a track name to open its own menu.

![Settings menus](https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/settings_gifs/settings_menues.gif)

## Showing and hiding tracks

Hide a track from its own menu or from **Settings**. Use **Settings** to show it again.

![Hide and show tracks](https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/settings_gifs/hide_and_show.gif)

## Reordering tracks

Drag the gray box on the left of the track or click the arrows in **Settings**.

![Moving tracks](https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/settings_gifs/moving_tracks.gif)

## Collapsing tracks and changing track heights

Set separate collapsed and expanded heights for dot tracks. Expanded band tracks grow to fit all overlapping bands.

![Collapse tracks change heights](https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/settings_gifs/collapsing_tracks_changing_heights.gif)

## Selecting multiple annotations

Choose one or more tracks under **Annotation sources**.

![Multiple annotations](https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/settings_gifs/multiple_annotations.gif)

## Navigating to highlights

Press **M** or click the pencil to enter marker mode, then drag across a region. To return to it later, click the arrow next to it under **Highlights**.

![Navigate to highlights](https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/settings_gifs/navigate_to_highlights.gif)

## Highlight tracks by annotation

Under **Color tracks by**, select annotation sources to shade the matching regions in other tracks.

![Highlight tracks by annotation](https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/settings_gifs/highlight_tracks_on_annotation.gif)

## Add or remove a sample

Under **Samples**, choose a sample and click **+** to add its tracks. The list shows samples from the same genome build. Removing a sample from the view leaves its stored data untouched.

![Add or remove a sample](https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/settings_gifs/add_and_remove_samples.gif)

## Save and restore a layout

Gens saves layouts in your browser by sample type combination. Under **Settings → User profile**, check **Current profile key** to see which layout applies. For example, a tumor alone uses `tumor` and a tumor with a normal sample uses `normal+tumor`.

Use **Reset profile** to restore the administrator's default for that key, or the built-in layout if no default is configured.

Click **Toggle advanced settings** to find **Export profile settings** and **Import profile settings**. Both use JSON files.
