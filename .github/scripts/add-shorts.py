#!/usr/bin/env python3
"""Apply the YuuZTube Shorts feature to the bundled Android project.
Original PlayTube source and GPL-3.0+ attribution are retained.
"""
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
src = root / "app/src/main/java/com/arslandaim/playtube"

def edit(path, pairs):
    text = path.read_text(encoding="utf-8")
    for before, after in pairs:
        if text.count(before) != 1:
            raise SystemExit(f"Unexpected source in {path}: {before[:100]!r}")
        text = text.replace(before, after, 1)
    path.write_text(text, encoding="utf-8")

edit(src / "ui/navigation/Destinations.kt", [
    ('        is Home -> "Home"', '        is Home -> "Home"\n        is Shorts -> "Shorts"'),
    ('    @Serializable data object Subscriptions : Destination {', '    @Serializable data object Shorts : Destination {\n        override val isTopLevel: Boolean get() = true\n    }\n    @Serializable data object Subscriptions : Destination {'),
    ('        route.contains("Home") -> Destination.Home', '        route.contains("Shorts") -> Destination.Shorts\n        route.contains("Home") -> Destination.Home'),
])
edit(src / "MainActivity.kt", [
    ('        Triple(Destination.Home, Icons.Default.Home, stringResource(R.string.tab_for_you)),', '        Triple(Destination.Home, Icons.Default.Home, stringResource(R.string.tab_for_you)),\n        Triple(Destination.Shorts, Icons.Default.PlayArrow, stringResource(R.string.tab_shorts)),'),
])
edit(src / "ui/navigation/NavGraph.kt", [
    ('import com.arslandaim.playtube.ui.screens.home.HomeScreen', 'import com.arslandaim.playtube.ui.screens.shorts.ShortsScreen\nimport com.arslandaim.playtube.ui.screens.shorts.ShortsViewModel\nimport com.arslandaim.playtube.ui.screens.home.HomeScreen'),
    ('        composable<Destination.Subscriptions> {', '        composable<Destination.Shorts> {\n            val viewModel: ShortsViewModel = hiltViewModel()\n            ShortsScreen(viewModel = viewModel, onVideoClick = { video ->\n                playerViewModel.loadVideo(video)\n            })\n        }\n        composable<Destination.Subscriptions> {'),
])
resources = root / "app/src/main/res/values/strings.xml"
edit(resources, [('</resources>', '    <string name="tab_shorts">Shorts</string>\n</resources>')])
edit(root / "app/build.gradle.kts", [('versionCode = 19', 'versionCode = 20'), ('versionName = "1.4.4-yuuz.1"', 'versionName = "1.4.4-yuuz.2"')])
shorts = src / "ui/screens/shorts/ShortsScreen.kt"
shorts.parent.mkdir(parents=True, exist_ok=True)
shorts.write_text(r'''/*
 * YuuZTube Shorts extension (2026), YuuZGilakPrompt.
 * Based on PlayTube by arslandaim-hub and contributors.
 * Licensed under GPL-3.0-or-later.
 */
package com.arslandaim.playtube.ui.screens.shorts

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.arslandaim.playtube.data.local.PreferencesManager
import com.arslandaim.playtube.domain.model.SearchItem
import com.arslandaim.playtube.domain.model.SearchSort
import com.arslandaim.playtube.domain.model.VideoItem
import com.arslandaim.playtube.domain.repository.SearchRepository
import com.arslandaim.playtube.utils.AiContentDetector
import com.arslandaim.playtube.utils.VideoUtils
import com.arslandaim.playtube.ui.components.ThumbnailImage
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.TimeoutCancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeout

data class ShortsState(
    val loading: Boolean = false,
    val videos: List<VideoItem> = emptyList(),
    val message: String? = null
)

@HiltViewModel
class ShortsViewModel @Inject constructor(
    private val repository: SearchRepository,
    private val preferences: PreferencesManager
) : ViewModel() {
    private val _state = MutableStateFlow(ShortsState())
    val state = _state.asStateFlow()
    private var request: Job? = null

    init { search("") }

    fun search(topic: String) {
        request?.cancel()
        val query = listOf(topic.trim().take(100), "#shorts")
            .filter { it.isNotBlank() }.joinToString(" ")
        _state.value = ShortsState(loading = true)
        request = viewModelScope.launch {
            try {
                val videos = withTimeout(25000L) {
                    val blockAi = preferences.isBlockAiContentEnabled.first()
                    val initial = repository.search(query)
                    val results = initial.items.toMutableList()
                    val next = initial.nextPage
                    if (results.filterIsInstance<SearchItem.Video>()
                            .count { VideoUtils.isShort(it.video) } < 12 && next != null) {
                        results.addAll(repository.fetchNextPage(query, SearchSort.RELEVANCE, page = next).items)
                    }
                    results.filterIsInstance<SearchItem.Video>()
                        .map { it.video }
                        .filter { it.id.isNotBlank() && VideoUtils.isShort(it) }
                        .filter { !blockAi || !AiContentDetector.isAiContent(it) }
                        .distinctBy { it.id }
                        .take(24)
                }
                _state.value = ShortsState(
                    videos = videos,
                    message = if (videos.isEmpty()) "No Shorts found. Try another search or refresh." else null
                )
            } catch (e: TimeoutCancellationException) {
                _state.value = ShortsState(message = "Connection timed out. Try again.")
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                _state.value = ShortsState(message = "Could not load Shorts. Check your connection.")
            }
        }
    }
}

@Composable
fun ShortsScreen(viewModel: ShortsViewModel, onVideoClick: (VideoItem) -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    var topic by rememberSaveable { mutableStateOf("") }
    Column(Modifier.fillMaxSize().padding(horizontal = 12.dp)) {
        Text("Shorts", style = MaterialTheme.typography.headlineMedium,
            modifier = Modifier.padding(top = 12.dp, bottom = 4.dp))
        Text("Short videos", color = MaterialTheme.colorScheme.onSurfaceVariant,
            style = MaterialTheme.typography.bodySmall)
        Row(Modifier.fillMaxWidth().padding(vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedTextField(
                value = topic, onValueChange = { topic = it.take(100) },
                label = { Text("Search Shorts") }, singleLine = true,
                modifier = Modifier.weight(1f)
            )
            Button(onClick = { viewModel.search(topic) }, enabled = !state.loading) {
                Text("Search")
            }
        }
        when {
            state.loading -> Box(Modifier.weight(1f).fillMaxWidth(), contentAlignment = Alignment.Center) {
                CircularProgressIndicator()
            }
            state.videos.isEmpty() -> Column(
                Modifier.weight(1f).fillMaxWidth(),
                verticalArrangement = Arrangement.Center,
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Text(state.message ?: "No Shorts found.")
                TextButton(onClick = { viewModel.search(topic) }) { Text("Try again") }
            }
            else -> LazyVerticalGrid(
                columns = GridCells.Fixed(2),
                modifier = Modifier.weight(1f),
                contentPadding = PaddingValues(bottom = 140.dp),
                horizontalArrangement = Arrangement.spacedBy(10.dp),
                verticalArrangement = Arrangement.spacedBy(14.dp)
            ) {
                items(state.videos, key = { it.id }) { video ->
                    Column(Modifier.clip(RoundedCornerShape(14.dp)).clickable { onVideoClick(video) }) {
                        Box(Modifier.fillMaxWidth().aspectRatio(9f / 14f)
                            .clip(RoundedCornerShape(14.dp)), contentAlignment = Alignment.Center) {
                            ThumbnailImage(
                                videoId = video.id, thumbnailUrl = video.thumbnailUrl,
                                modifier = Modifier.fillMaxSize(), contentScale = ContentScale.Crop
                            )
                            Surface(color = Color.Black.copy(alpha = .65f), shape = RoundedCornerShape(24.dp)) {
                                Icon(Icons.Default.PlayArrow, contentDescription = "Play Short",
                                    tint = Color.White, modifier = Modifier.padding(10.dp).size(25.dp))
                            }
                        }
                        Text(video.title, maxLines = 2, overflow = TextOverflow.Ellipsis,
                            style = MaterialTheme.typography.titleSmall, modifier = Modifier.padding(top = 6.dp))
                        Text(video.uploaderName, maxLines = 1, overflow = TextOverflow.Ellipsis,
                            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
        }
    }
}
''', encoding="utf-8")
print("YuuZTube Shorts patch applied successfully.")
