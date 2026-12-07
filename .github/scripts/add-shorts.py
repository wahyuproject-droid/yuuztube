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
    ('derivedStateOf { showBars && currentScreen !is Destination.Search }', 'derivedStateOf { showBars && currentScreen !is Destination.Search && currentScreen !is Destination.Shorts }'),
    ('        Triple(Destination.Home, Icons.Default.Home, stringResource(R.string.tab_for_you)),', '        Triple(Destination.Home, Icons.Default.Home, stringResource(R.string.tab_for_you)),\n        Triple(Destination.Shorts, Icons.Default.PlayArrow, stringResource(R.string.tab_shorts)),'),
])
edit(src / "ui/navigation/NavGraph.kt", [
    ('import com.arslandaim.playtube.ui.screens.home.HomeScreen', 'import com.arslandaim.playtube.ui.screens.shorts.ShortsScreen\nimport com.arslandaim.playtube.ui.screens.shorts.ShortsViewModel\nimport com.arslandaim.playtube.ui.screens.home.HomeScreen'),
    ('        composable<Destination.Subscriptions> {', '        composable<Destination.Shorts> {\n            val viewModel: ShortsViewModel = hiltViewModel()\n            androidx.compose.runtime.LaunchedEffect(Unit) {\n                playerViewModel.miniPlayerManager.close { playerViewModel.stopPlayback() }\n            }\n            ShortsScreen(viewModel = viewModel, onLiveClick = { video -> playerViewModel.loadVideo(video) })\n        }\n        composable<Destination.Subscriptions> {'),
])
resources = root / "app/src/main/res/values/strings.xml"
edit(resources, [('</resources>', '    <string name="tab_shorts">Shorts</string>\n</resources>')])
edit(root / "app/build.gradle.kts", [('versionCode = 19', 'versionCode = 28'), ('versionName = "1.4.4-yuuz.1"', 'versionName = "1.4.4-yuuz.10"')])
edit(src / "domain/model/StreamBundle.kt", [
    ('val extractedAt: Long = System.currentTimeMillis()', 'val extractedAt: Long = System.currentTimeMillis(),\n    val ageLimit: Int = -1'),
])
edit(src / "data/repository/VideoRepositoryImpl.kt", [
    ('subtitles = subtitlesDeferred.await()', 'subtitles = subtitlesDeferred.await(),\n                        ageLimit = streamInfo.ageLimit'),
])
edit(src / "domain/model/VideoItem.kt", [
    ('val isShort: Boolean = false', 'val isShort: Boolean = false,\n    val isLive: Boolean = false'),
])
edit(src / "data/repository/SearchRepositoryImpl.kt", [
    ('            isShort = isShort', '            isShort = isShort,\n            isLive = item.streamType == org.schabi.newpipe.extractor.stream.StreamType.LIVE_STREAM'),
])
edit(src / "data/local/PreferencesManager.kt", [
    ('preferences[PIP_ENABLED] ?: false', 'preferences[PIP_ENABLED] ?: true'),
])
edit(src / "ui/screens/player/PlayerViewModel.kt", [
    ('if (!playbackManager.isPlaying.value && playbackManager.player.playWhenReady) playbackManager.resume()', 'if (!playbackManager.player.playWhenReady) playbackManager.resume()'),
    ('if (!isSameVideo || playbackManager.player.playbackState == Player.STATE_IDLE) {\n                        playbackManager.play(videoId, bundle, it, resumePos)\n                    }', 'if (!isSameVideo || playbackManager.player.playbackState == Player.STATE_IDLE || playbackManager.player.playbackState == Player.STATE_ENDED) {\n                        playbackManager.play(videoId, bundle, it, resumePos)\n                    } else if (!playbackManager.player.playWhenReady) {\n                        playbackManager.resume()\n                    }'),
    ('viewModelScope.launch { playbackManager.player.seekTo(getResumePosition(videoId)) }\n        }\n        _currentQuality.value = "Local', 'viewModelScope.launch { playbackManager.player.seekTo(getResumePosition(videoId)) }\n        } else if (!playbackManager.player.playWhenReady) {\n            playbackManager.resume()\n        }\n        _currentQuality.value = "Local'),
])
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
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.pager.VerticalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Pause
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Share
import androidx.compose.material.icons.filled.VolumeOff
import androidx.compose.material.icons.filled.VolumeUp
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.media3.common.MediaItem
import androidx.media3.common.MimeTypes
import androidx.media3.common.Player
import androidx.media3.common.PlaybackException
import androidx.media3.common.AudioAttributes
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import androidx.media3.exoplayer.source.MergingMediaSource
import com.arslandaim.playtube.ui.components.player.VideoPlayerView
import com.arslandaim.playtube.domain.repository.VideoRepository
import com.arslandaim.playtube.domain.model.StreamBundle
import android.content.Intent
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
import org.schabi.newpipe.extractor.Page
import com.arslandaim.playtube.domain.model.PaginatedList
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

private val Accent = Color(0xFFFF416C)

data class ShortsState(
    val loading: Boolean = false,
    val loadingMore: Boolean = false,
    val videos: List<VideoItem> = emptyList(),
    val message: String? = null,
    val hasMore: Boolean = false,
    val generation: Int = 0,
    val live: Boolean = false
)

@HiltViewModel
class ShortsViewModel @Inject constructor(
    private val repository: SearchRepository,
    private val preferences: PreferencesManager,
    private val videoRepository: VideoRepository
) : ViewModel() {
    private val _state = MutableStateFlow(ShortsState())
    val state = _state.asStateFlow()
    private var request: Job? = null
    private var cursor: Page? = null
    private var currentQuery = "#shorts"
    private var generation = 0

    init { search("") }

    suspend fun resolve(video: VideoItem): StreamBundle = withTimeout(25000L) {
        videoRepository.getStreamBundle(video.id)
    }

    private data class Batch(val videos: List<VideoItem>, val next: Page?)

    private suspend fun collectBatch(
        query: String, initial: PaginatedList<SearchItem>, knownIds: Set<String>, blockAi: Boolean, live: Boolean
    ): Batch {
        val videos = mutableListOf<VideoItem>()
        val seen = knownIds.toMutableSet()
        var page = initial
        var pages = 0
        while (true) {
            pages++
            for (item in page.items.filterIsInstance<SearchItem.Video>()) {
                val video = item.video
                if (video.id.isNotBlank() && (if (live) video.isLive else !video.isLive && VideoUtils.isShort(video)) &&
                    (!blockAi || !AiContentDetector.isAiContent(video)) && seen.add(video.id)) {
                    videos.add(video)
                }
            }
            val next = page.nextPage
            if (next == null || pages >= 4 || videos.size >= 30) {
                return Batch(videos, next)
            }
            page = repository.fetchNextPage(query, SearchSort.RELEVANCE, page = next)
            if (page.nextPage == next && page.items.isEmpty()) return Batch(videos, null)
        }
    }

    fun search(topic: String, live: Boolean = _state.value.live) {
        request?.cancel()
        val token = ++generation
        val query = listOf(topic.trim().take(100), if (live) "live" else "#shorts")
            .filter { it.isNotBlank() }.joinToString(" ")
        currentQuery = query
        cursor = null
        _state.value = ShortsState(loading = true, generation = token, live = live)
        request = viewModelScope.launch {
            try {
                val batch = withTimeout(40000L) {
                    val blockAi = preferences.isBlockAiContentEnabled.first()
                    collectBatch(query, repository.search(query), emptySet(), blockAi, live)
                }
                if (generation != token) return@launch
                cursor = batch.next
                _state.value = ShortsState(videos = batch.videos, hasMore = batch.next != null,
                    generation = token, live = live, message = if (batch.videos.isEmpty()) "No matching videos in this batch." else null)
            } catch (e: TimeoutCancellationException) {
                if (generation == token) _state.value = ShortsState(generation = token, live = live, message = "Connection timed out. Try again.")
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                if (generation == token) _state.value = ShortsState(generation = token, live = live, message = "Could not load videos. Check your connection.")
            }
        }
    }

    fun loadMore() {
        val old = _state.value
        val next = cursor ?: return
        if (old.loading || old.loadingMore) return
        val token = generation
        val query = currentQuery
        _state.value = old.copy(loadingMore = true, message = null)
        request = viewModelScope.launch {
            try {
                val batch = withTimeout(40000L) {
                    val blockAi = preferences.isBlockAiContentEnabled.first()
                    collectBatch(query, repository.fetchNextPage(query, SearchSort.RELEVANCE, page = next),
                        old.videos.map { it.id }.toSet(), blockAi, old.live)
                }
                if (generation != token) return@launch
                cursor = if (batch.next == next && batch.videos.isEmpty()) null else batch.next
                _state.value = old.copy(videos = old.videos + batch.videos,
                    hasMore = cursor != null, loadingMore = false,
                    message = if (batch.videos.isEmpty()) "Tidak ada video baru di batch ini." else null)
            } catch (e: TimeoutCancellationException) {
                if (generation == token) _state.value = old.copy(loadingMore = false, message = "Connection timed out. Retry.")
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                if (generation == token) _state.value = old.copy(loadingMore = false, message = "Could not load more. Retry.")
            }
        }
    }
}

@OptIn(androidx.compose.foundation.ExperimentalFoundationApi::class)
@androidx.annotation.OptIn(UnstableApi::class)
@Composable
fun ShortsScreen(viewModel: ShortsViewModel) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    var topic by rememberSaveable { mutableStateOf("") }
    var showSearch by rememberSaveable { mutableStateOf(false) }
    var autoplay by rememberSaveable { mutableStateOf(true) }
    LaunchedEffect(Unit) { if (state.live) viewModel.search("", live = false) }
    Box(Modifier.fillMaxSize().background(Color.Black)
        .statusBarsPadding().navigationBarsPadding().padding(bottom = 62.dp)) {
        when {
            state.loading -> CircularProgressIndicator(Modifier.align(Alignment.Center), color = Color.White)
            state.live || state.videos.isEmpty() -> Column(
                Modifier.align(Alignment.Center).padding(24.dp),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Text(state.message ?: if (state.live) "No live broadcasts found." else "No Shorts found.", color = Color.White)
                if (state.loadingMore) {
                    CircularProgressIndicator(color = Color.White)
                } else if (state.hasMore) {
                    TextButton(onClick = { viewModel.loadMore() }) { Text(if (state.live) "Load more live" else "Load more Shorts", color = Color.White) }
                }
                TextButton(onClick = { viewModel.search(topic) }, enabled = !state.loadingMore) {
                    Text("Try again", color = Color.White)
                }
            }
            else -> key(state.generation) {
                val shortVideos = state.videos.filterNot { it.isLive }
                val pager = rememberPagerState(pageCount = { shortVideos.size })
                var playingId by remember { mutableStateOf<String?>(null) }
                LaunchedEffect(pager.currentPage, pager.isScrollInProgress, autoplay, showSearch) {
                    playingId = if (!pager.isScrollInProgress && autoplay && !showSearch && !state.live) {
                        shortVideos.getOrNull(pager.currentPage)?.id
                    } else null
                }
                VerticalPager(
                    state = pager,
                    modifier = Modifier.fillMaxSize(),
                    key = { shortVideos[it].id },
                    beyondViewportPageCount = 0
                ) { page ->
                    val video = shortVideos[page]
                    val active = page == pager.currentPage && !pager.isScrollInProgress && !showSearch
                    ShortPage(
                        video = video,
                        position = page + 1,
                        total = shortVideos.size,
                        active = active && playingId == video.id,
                        viewModel = viewModel,
                        onPlay = { if (active) playingId = video.id },
                        onStop = { if (playingId == video.id) playingId = null },
                        loadMore = if (page == shortVideos.lastIndex && state.hasMore) {
                            { viewModel.loadMore() }
                        } else null,
                        loadingMore = state.loadingMore,
                        moreMessage = if (page == shortVideos.lastIndex) state.message else null
                    )
                }
            }
        }
        Column(Modifier.align(Alignment.TopCenter).fillMaxWidth()
            .background(Brush.verticalGradient(listOf(Color.Black.copy(alpha = .82f), Color.Transparent)))
            .padding(horizontal = 16.dp, vertical = 8.dp)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween) {
                Row(
                    Modifier.clip(RoundedCornerShape(30.dp))
                        .background(Brush.linearGradient(listOf(Color.White.copy(alpha = .22f), Color.Black.copy(alpha = .62f))))
                        .border(1.dp, Color.White.copy(alpha = .34f), RoundedCornerShape(30.dp))
                        .padding(4.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text("Shorts", color = Color.White, fontWeight = FontWeight.ExtraBold,
                        style = MaterialTheme.typography.titleMedium,
                        modifier = Modifier.padding(horizontal = 14.dp, vertical = 8.dp))
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    if (!state.live) TextButton(onClick = { autoplay = !autoplay }) {
                        Text(if (autoplay) "Auto: On" else "Auto: Off", color = Color.White,
                            style = MaterialTheme.typography.labelMedium)
                    }
                    IconButton(onClick = { showSearch = !showSearch }) {
                        Icon(if (showSearch) Icons.Default.Close else Icons.Default.Search,
                            contentDescription = if (state.live) "Search Live" else "Search Shorts", tint = Color.White)
                    }
                }
            }
            if (showSearch) {
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(value = topic, onValueChange = { topic = it.take(100) },
                        label = { Text(if (state.live) "Search Live" else "Search Shorts", color = Color.White) }, singleLine = true,
                        colors = OutlinedTextFieldDefaults.colors(focusedTextColor = Color.White,
                            unfocusedTextColor = Color.White, unfocusedBorderColor = Color.Gray),
                        modifier = Modifier.weight(1f))
                    Button(onClick = { viewModel.search(topic); showSearch = false },
                        enabled = !state.loading) { Text("Search") }
                }
            }
        }
    }
}

@androidx.annotation.OptIn(UnstableApi::class)
@Composable
private fun ShortPage(
    video: VideoItem, position: Int, total: Int, active: Boolean,
    viewModel: ShortsViewModel, onPlay: () -> Unit, onStop: () -> Unit,
    loadMore: (() -> Unit)?, loadingMore: Boolean, moreMessage: String?
) {
    if (video.isLive) return
    val context = LocalContext.current
    Box(Modifier.fillMaxSize().background(Color.Black)) {
        if (active) {
            InlineShortPlayer(video, viewModel, onStop)
        } else {
            ThumbnailImage(videoId = video.id, thumbnailUrl = video.thumbnailUrl,
                contentScale = ContentScale.Fit, modifier = Modifier.fillMaxSize())
            Box(Modifier.fillMaxSize().clickable(onClick = onPlay), contentAlignment = Alignment.Center) {
                Surface(color = Color.White.copy(alpha = .19f), shape = RoundedCornerShape(48.dp), border = androidx.compose.foundation.BorderStroke(1.dp, Color.White.copy(alpha = .4f))) {
                    Icon(Icons.Default.PlayArrow, contentDescription = if (video.isLive) "Watch live" else "Play Short",
                        tint = Color.White, modifier = Modifier.padding(16.dp).size(40.dp))
                }
            }
        }
        Column(Modifier.align(Alignment.BottomStart).fillMaxWidth()
            .background(Brush.verticalGradient(listOf(Color.Transparent, Color.Black.copy(alpha = .9f))))
            .padding(start = 16.dp, end = 74.dp, top = 34.dp, bottom = 20.dp)) {
            if (video.isLive) {
                Surface(color = Accent, shape = RoundedCornerShape(7.dp)) {
                    Text("LIVE", color = Color.White, fontWeight = FontWeight.Bold,
                        style = MaterialTheme.typography.labelSmall,
                        modifier = Modifier.padding(horizontal = 9.dp, vertical = 4.dp))
                }
                Spacer(Modifier.height(7.dp))
            }
            Row(verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(9.dp)) {
                Box(Modifier.size(32.dp).clip(CircleShape).background(Color.White.copy(alpha = .16f)),
                    contentAlignment = Alignment.Center) {
                    Text(video.uploaderName.take(1).uppercase(), fontWeight = FontWeight.Bold,
                        color = Color.White)
                }
                Text(video.uploaderName, color = Color.White, fontWeight = FontWeight.SemiBold,
                    style = MaterialTheme.typography.titleMedium, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
            Spacer(Modifier.height(5.dp))
            Text(video.title, color = Color.White, maxLines = 3,
                overflow = TextOverflow.Ellipsis, style = MaterialTheme.typography.bodyLarge)
            Spacer(Modifier.height(7.dp))
            Text("$position / $total  •  " + if (position < total) "Swipe up for next" else "End of batch",
                color = Color.White.copy(alpha = .72f), style = MaterialTheme.typography.bodySmall)
            if (moreMessage != null) Text(moreMessage, color = Color.White,
                style = MaterialTheme.typography.bodySmall)
            if (loadMore != null) {
                if (loadingMore) {
                    CircularProgressIndicator(Modifier.padding(top = 8.dp).size(24.dp), color = Color.White)
                } else {
                    Button(onClick = loadMore, modifier = Modifier.padding(top = 8.dp)) {
                        Text(if (video.isLive) "Load more live" else "Load more Shorts")
                    }
                }
            }
        }
        Column(Modifier.align(Alignment.BottomEnd).padding(end = 10.dp, bottom = 22.dp)
            .clip(RoundedCornerShape(26.dp)).background(Color.Black.copy(alpha = .45f))
            .border(1.dp, Color.White.copy(alpha = .22f), RoundedCornerShape(26.dp)).padding(6.dp),
            horizontalAlignment = Alignment.CenterHorizontally) {
            IconButton(onClick = {
                val intent = Intent(Intent.ACTION_SEND).apply {
                    type = "text/plain"
                    putExtra(Intent.EXTRA_TEXT, (if (video.isLive) "https://www.youtube.com/watch?v=" else "https://www.youtube.com/shorts/") + video.id)
                }
                context.startActivity(Intent.createChooser(intent, "Share video"))
            }) {
                Icon(Icons.Default.Share, contentDescription = "Share video", tint = Color.White)
            }
            Text("Share", color = Color.White, style = MaterialTheme.typography.labelSmall)
        }
    }
}

@Composable
fun LiveFeedScreen(viewModel: ShortsViewModel, onLiveClick: (VideoItem) -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val scope = rememberCoroutineScope()
    var topic by rememberSaveable { mutableStateOf("") }
    var openingId by remember { mutableStateOf<String?>(null) }
    var openError by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(Unit) { if (!state.live) viewModel.search("", live = true) }
    val liveVideos = if (state.live) state.videos.filter { it.isLive } else emptyList()
    val openLive: (VideoItem) -> Unit = { video ->
        if (openingId == null) {
            openingId = video.id
            openError = null
            scope.launch {
                try {
                    val bundle = viewModel.resolve(video)
                    when {
                        bundle.ageLimit != 0 -> openError = "Video dibatasi atau rating usia tidak tersedia."
                        !bundle.isLive || bundle.isUpcoming -> openError = "Siaran belum mulai atau sudah berakhir."
                        else -> onLiveClick(video)
                    }
                } catch (e: TimeoutCancellationException) { openError = "Koneksi timeout. Coba lagi." }
                catch (e: CancellationException) { throw e }
                catch (e: Exception) { openError = "Live tidak bisa dibuka. Coba lagi." }
                finally { openingId = null }
            }
        }
    }
    val scheme = MaterialTheme.colorScheme
    LazyColumn(
        Modifier.fillMaxSize().background(Brush.verticalGradient(listOf(scheme.surfaceContainer, scheme.background, scheme.background))),
        contentPadding = PaddingValues(start = 14.dp, end = 14.dp, top = 12.dp, bottom = 90.dp),
        verticalArrangement = Arrangement.spacedBy(18.dp)
    ) {
        item {
            Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(26.dp))
                .background(Brush.linearGradient(listOf(scheme.primary.copy(alpha = .14f), scheme.surfaceContainer)))
                .border(1.dp, scheme.outlineVariant.copy(alpha = .7f), RoundedCornerShape(26.dp)).padding(18.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(10.dp).clip(CircleShape).background(Accent))
                    Spacer(Modifier.width(9.dp))
                    Text("Live sekarang", style = MaterialTheme.typography.headlineSmall,
                        fontWeight = FontWeight.ExtraBold, color = scheme.onSurface)
                }
                Text("Temukan siaran langsung favoritmu", style = MaterialTheme.typography.bodyMedium, color = scheme.onSurfaceVariant)
                Spacer(Modifier.height(14.dp))
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(value = topic, onValueChange = { topic = it.take(100) },
                        singleLine = true, label = { Text("Cari live") }, shape = RoundedCornerShape(22.dp),
                        modifier = Modifier.weight(1f))
                    FilledIconButton(onClick = { openError = null; viewModel.search(topic, live = true) }, enabled = openingId == null) {
                        Icon(Icons.Default.Search, contentDescription = "Cari live")
                    }
                }
            }
        }
        if (openError != null) item { Text(openError ?: "", color = scheme.error, modifier = Modifier.padding(horizontal = 6.dp)) }
        if (state.loading || !state.live) item {
            Box(Modifier.fillMaxWidth().padding(36.dp), contentAlignment = Alignment.Center) { CircularProgressIndicator(color = Accent) }
        }
        items(liveVideos, key = { it.id }) { video ->
            val shape = RoundedCornerShape(24.dp)
            Column(Modifier.fillMaxWidth().clip(shape)
                .background(Brush.linearGradient(listOf(scheme.surfaceContainerHigh, scheme.surfaceContainer)))
                .border(1.dp, scheme.outlineVariant.copy(alpha = .65f), shape)
                .clickable(enabled = openingId == null) { openLive(video) }) {
                Box(Modifier.fillMaxWidth().aspectRatio(16f / 9f)) {
                    ThumbnailImage(videoId = video.id, thumbnailUrl = video.thumbnailUrl,
                        modifier = Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
                    Surface(Modifier.align(Alignment.BottomEnd).padding(10.dp),
                        color = Accent, shape = RoundedCornerShape(8.dp)) {
                        Text("LIVE", color = Color.White, fontWeight = FontWeight.Bold,
                            style = MaterialTheme.typography.labelMedium, modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp))
                    }
                    if (openingId == video.id) Box(Modifier.fillMaxSize().background(Color.Black.copy(alpha = .55f)),
                        contentAlignment = Alignment.Center) { CircularProgressIndicator(color = Color.White) }
                }
                Row(Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(40.dp).clip(CircleShape).background(scheme.primaryContainer), contentAlignment = Alignment.Center) {
                        Text(video.uploaderName.take(1).uppercase(), fontWeight = FontWeight.Bold, color = scheme.onPrimaryContainer)
                    }
                    Spacer(Modifier.width(12.dp))
                    Column(Modifier.weight(1f)) {
                        Text(video.title, maxLines = 2, overflow = TextOverflow.Ellipsis,
                            style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold, color = scheme.onSurface)
                        Text(video.uploaderName, maxLines = 1, overflow = TextOverflow.Ellipsis,
                            style = MaterialTheme.typography.bodySmall, color = scheme.onSurfaceVariant)
                    }
                }
            }
        }
        if (state.live && !state.loading) item {
            Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
                if (state.message != null) Text(state.message ?: "", color = scheme.onSurfaceVariant)
                if (state.loadingMore) CircularProgressIndicator(color = Accent)
                else if (state.hasMore) OutlinedButton(onClick = { viewModel.loadMore() }) { Text("Muat lainnya") }
                if (liveVideos.isEmpty()) TextButton(onClick = { viewModel.search(topic, live = true) }) { Text("Coba lagi") }
            }
        }
    }
}

@androidx.annotation.OptIn(UnstableApi::class)
@Composable
private fun InlineShortPlayer(video: VideoItem, viewModel: ShortsViewModel, onStop: () -> Unit) {
    val context = LocalContext.current
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    val player = remember(video.id) {
        ExoPlayer.Builder(context.applicationContext).build().apply {
            setAudioAttributes(AudioAttributes.DEFAULT, true)
            repeatMode = Player.REPEAT_MODE_OFF
        }
    }
    var loading by remember { mutableStateOf(true) }
    var ready by remember { mutableStateOf(false) }
    var playing by remember { mutableStateOf(false) }
    var muted by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var ended by remember { mutableStateOf(false) }
    DisposableEffect(player, lifecycle) {
        val listener = object : Player.Listener {
            override fun onPlaybackStateChanged(state: Int) {
                loading = state == Player.STATE_BUFFERING
                if (state == Player.STATE_READY) ready = true
                ended = state == Player.STATE_ENDED
            }
            override fun onIsPlayingChanged(isPlaying: Boolean) { playing = isPlaying }
            override fun onPlayerError(exception: PlaybackException) {
                loading = false
                error = "Unable to play this video."
            }
        }
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_PAUSE || event == Lifecycle.Event.ON_STOP) player.pause()
        }
        player.addListener(listener)
        lifecycle.addObserver(observer)
        onDispose {
            lifecycle.removeObserver(observer)
            player.removeListener(listener)
            player.release()
        }
    }
    LaunchedEffect(video.id, player) {
        try {
            val bundle = viewModel.resolve(video)
            if (bundle.ageLimit != 0) {
                loading = false
                error = "This video is restricted or its age rating is unavailable."
                return@LaunchedEffect
            }
            if (bundle.isUpcoming || bundle.isLive != video.isLive) {
                loading = false
                error = "This broadcast or video is no longer available."
                return@LaunchedEffect
            }
            val stream = bundle.videoStreams.filter { it.url.startsWith("https://") }
                .filter { !video.isLive || it.format.lowercase() in listOf("m3u8", "mpd") }
                .minByOrNull { kotlin.math.abs((it.quality.substringBefore("p").filter(Char::isDigit).toIntOrNull() ?: 480) - 480) }
                ?: error("No available video stream")
            val factory = DefaultMediaSourceFactory(context)
            val item = MediaItem.Builder().setUri(stream.url).apply {
                when (stream.format.lowercase()) {
                    "m3u8" -> setMimeType(MimeTypes.APPLICATION_M3U8)
                    "mpd" -> setMimeType(MimeTypes.APPLICATION_MPD)
                }
            }.build()
            val source = factory.createMediaSource(item)
            if (stream.isAdaptive && !video.isLive) {
                val audio = bundle.bestAudioStreamUrl?.takeIf { it.startsWith("https://") }
                    ?: bundle.audioStreams.firstOrNull { it.url.startsWith("https://") }?.url
                    ?: error("No available audio stream")
                player.setMediaSource(MergingMediaSource(source, factory.createMediaSource(MediaItem.fromUri(audio))))
            } else {
                player.setMediaSource(source)
            }
            player.prepare()
            // Start the selected page only. No automatic page advance or looping.
            player.playWhenReady = lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)
        } catch (e: TimeoutCancellationException) {
            error = "Connection timed out."
            loading = false
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            error = "Unable to load this video."
            loading = false
        }
    }
    Box(Modifier.fillMaxSize().background(Color.Black)) {
        VideoPlayerView(player, modifier = Modifier.fillMaxSize())
        Box(Modifier.fillMaxSize().clickable {
            if (ready && error == null) {
                if (ended) { if (video.isLive) player.seekToDefaultPosition() else player.seekTo(0); player.play() }
                else if (player.isPlaying) player.pause() else player.play()
            }
        }, contentAlignment = Alignment.Center) {
            when {
                error != null -> Column(Modifier.padding(32.dp),
                    horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(error ?: "", color = Color.White)
                    TextButton(onClick = onStop) { Text("Back to preview", color = Color.White) }
                }
                loading || !ready -> Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    CircularProgressIndicator(color = Accent, modifier = Modifier.size(34.dp))
                    Spacer(Modifier.height(12.dp))
                    Text(if (video.isLive) "Connecting to live…" else "Loading video…", color = Color.White,
                        style = MaterialTheme.typography.labelMedium)
                }
                !playing || ended -> Icon(Icons.Default.PlayArrow, contentDescription = "Play",
                    tint = Color.White, modifier = Modifier.size(64.dp))
            }
        }
        if (ready && error == null) {
            Row(Modifier.align(Alignment.CenterEnd).padding(end = 8.dp),
                verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = {
                    if (ended) { if (video.isLive) player.seekToDefaultPosition() else player.seekTo(0); player.play() }
                    else if (player.isPlaying) player.pause() else player.play()
                }) { Icon(if (playing) Icons.Default.Pause else Icons.Default.PlayArrow,
                    contentDescription = "Play or pause", tint = Color.White) }
                IconButton(onClick = { muted = !muted; player.volume = if (muted) 0f else 1f }) {
                    Icon(if (muted) Icons.Default.VolumeOff else Icons.Default.VolumeUp,
                        contentDescription = "Mute or unmute", tint = Color.White)
                }
            }
        }
    }
}
''', encoding="utf-8")
print("YuuZTube tap-to-play video and Live patch applied successfully.")

# V10 UI, attribution, and playback refinements
edit(src / "ui/navigation/Destinations.kt", [["        is Shorts -> \"Shorts\"","        is Shorts -> \"Shorts\"\n        is Live -> \"Live\""],["    @Serializable data object Subscriptions : Destination {","    @Serializable data object Live : Destination {\n        override val isTopLevel: Boolean get() = true\n    }\n    @Serializable data object Subscriptions : Destination {"],["        route.contains(\"Shorts\") -> Destination.Shorts","        route.contains(\"Shorts\") -> Destination.Shorts\n        route.contains(\"Live\") -> Destination.Live"]])
edit(src / "MainActivity.kt", [["        Triple(Destination.Shorts, Icons.Default.PlayArrow, stringResource(R.string.tab_shorts)),","        Triple(Destination.Shorts, Icons.Default.PlayArrow, stringResource(R.string.tab_shorts)),\n        Triple(Destination.Live, Icons.Default.LiveTv, stringResource(R.string.tab_live)),"],["val BOTTOM_BAR_HEIGHT = 52.dp","val BOTTOM_BAR_HEIGHT = 62.dp"],["modifier = Modifier.fillMaxWidth(),\n                                    shape = androidx.compose.ui.graphics.RectangleShape,\n                                    tonalElevation = 3.dp,\n                                    shadowElevation = 0.dp,\n                                    border = null,\n                                    containerColor = MaterialTheme.colorScheme.surface","modifier = Modifier.fillMaxWidth().padding(horizontal = 8.dp),\n                                    shape = RoundedCornerShape(30.dp),\n                                    tonalElevation = 0.dp,\n                                    shadowElevation = 5.dp,\n                                    border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.onSurface.copy(alpha = .18f)),\n                                    containerColor = MaterialTheme.colorScheme.surface.copy(alpha = .92f)"],["tonalElevation = 3.dp,\n                                    border = null,\n                                    containerColor = MaterialTheme.colorScheme.surface","tonalElevation = 0.dp,\n                                    border = androidx.compose.foundation.BorderStroke(0.5.dp, MaterialTheme.colorScheme.onSurface.copy(alpha = .15f)),\n                                    containerColor = MaterialTheme.colorScheme.surface.copy(alpha = .92f)"],["style = MaterialTheme.typography.labelSmall.copy(fontSize = 11.sp)","style = MaterialTheme.typography.labelSmall.copy(fontSize = 10.sp)"],["indicatorColor = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.25f)","indicatorColor = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.65f)"]])
edit(src / "ui/navigation/NavGraph.kt", [["import com.arslandaim.playtube.ui.screens.shorts.ShortsScreen","import com.arslandaim.playtube.ui.screens.shorts.LiveFeedScreen\nimport com.arslandaim.playtube.ui.screens.shorts.ShortsScreen"],["            ShortsScreen(viewModel = viewModel, onLiveClick = { video -> playerViewModel.loadVideo(video) })","            ShortsScreen(viewModel = viewModel)"],["        composable<Destination.Subscriptions> {","        composable<Destination.Live> {\n            val viewModel: ShortsViewModel = hiltViewModel()\n            LiveFeedScreen(viewModel = viewModel, onLiveClick = { video -> playerViewModel.loadVideo(video) })\n        }\n        composable<Destination.Subscriptions> {"]])
edit(resources, [["    <string name=\"tab_shorts\">Shorts</string>","    <string name=\"tab_shorts\">Shorts</string>\n    <string name=\"tab_live\">Live</string>"],["<string name=\"yuuz_credit_title\">Credit</string>","<string name=\"yuuz_credit_title\">YuuZStudio • Credit</string>"],["<string name=\"yuuz_license_title\">License</string>","<string name=\"yuuz_license_title\">Lisensi YuuZTube</string>"],["<string name=\"yuuz_license_body\">Original copyright and license notices are preserved. GPL-covered code remains under the GPL. Corresponding source must be provided when required by the license.</string>","<string name=\"yuuz_license_body\">Modifikasi YuuZTube © 2026 YuuZGilakPrompt. Kode berlisensi GNU GPL-3.0-or-later; atribusi dan hak cipta PlayTube beserta kontributor tetap berlaku. Source edisi YuuZTube tersedia di repositori YuuZTube.</string>"]])
edit(src / "ui/screens/settings/SettingsScreen.kt", [["                    ElevatedCard(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(20.dp)) {\n                        SettingsItem(title = stringResource(R.string.yuuz_original_title),\n                            subtitle = stringResource(R.string.yuuz_original_subtitle), icon = Icons.Default.Code,\n                            onClick = { openLink(\"https://github.com/arslandaim-hub/PlayTube\") },\n                            trailingIcon = Icons.AutoMirrored.Filled.OpenInNew)\n                    }","                    YuuZInfoCard(Icons.Default.Code, \"YuuZTube Source\",\n                        \"Kode sumber edisi YuuZTube · GPL-3.0-or-later\", null,\n                        \"Buka source YuuZTube\", { openLink(\"https://github.com/wahyuproject-droid/yuuztube\") })"]])
edit(src / "utils/VideoUtils.kt", [["        if (item.isShortFormContent) return true","        if (item.streamType == org.schabi.newpipe.extractor.stream.StreamType.LIVE_STREAM) return false\n        if (item.isShortFormContent) return true"],["        if (video.isShort) return true","        if (video.isLive) return false\n        if (video.isShort) return true"]])
edit(src / "data/repository/SearchRepositoryImpl.kt", [["            isShort = isShort,","            isShort = isShort && item.streamType != org.schabi.newpipe.extractor.stream.StreamType.LIVE_STREAM,"]])
edit(src / "ui/screens/player/PlayerViewModel.kt", [["            if (!playbackManager.player.playWhenReady) playbackManager.resume()\n            return","            if (playbackManager.player.playbackState == Player.STATE_ENDED) {\n                if (video.isLive) playbackManager.player.seekToDefaultPosition() else playbackManager.player.seekTo(0L)\n            }\n            if (playbackManager.player.playbackState == Player.STATE_IDLE) playbackManager.player.prepare()\n            if (!playbackManager.player.playWhenReady || !playbackManager.isPlaying.value) playbackManager.resume()\n            return"]])
edit(src / "ui/screens/player/PlaybackManager.kt", [["            if (pauseDuration > 60_000L) {","            if (currentBundle?.isLive == true) {\n                player.seekToDefaultPosition()\n            } else if (pauseDuration > 60_000L) {"]])
edit(src / "ui/components/GlassSurface.kt", [["width = 0.5.dp,","width = 0.8.dp,"],["MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.30f)","MaterialTheme.colorScheme.onSurface.copy(alpha = 0.16f)"]])
edit(src / "ui/components/main/PlayTubeTopAppBar.kt", [[".clip(RoundedCornerShape(9.dp))",".clip(RoundedCornerShape(12.dp))"]])
print('YuuZTube V10 Liquid Glass overlay applied.')
