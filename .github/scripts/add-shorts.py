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
    ('        composable<Destination.Subscriptions> {', '        composable<Destination.Shorts> {\n            val viewModel: ShortsViewModel = hiltViewModel()\n            androidx.compose.runtime.LaunchedEffect(Unit) {\n                playerViewModel.miniPlayerManager.close { playerViewModel.stopPlayback() }\n            }\n            ShortsScreen(viewModel = viewModel)\n        }\n        composable<Destination.Subscriptions> {'),
])
resources = root / "app/src/main/res/values/strings.xml"
edit(resources, [('</resources>', '    <string name="tab_shorts">Shorts</string>\n</resources>')])
edit(root / "app/build.gradle.kts", [('versionCode = 19', 'versionCode = 23'), ('versionName = "1.4.4-yuuz.1"', 'versionName = "1.4.4-yuuz.5"')])
edit(src / "domain/model/StreamBundle.kt", [
    ('val extractedAt: Long = System.currentTimeMillis()', 'val extractedAt: Long = System.currentTimeMillis(),\n    val ageLimit: Int = -1'),
])
edit(src / "data/repository/VideoRepositoryImpl.kt", [
    ('subtitles = subtitlesDeferred.await()', 'subtitles = subtitlesDeferred.await(),\n                        ageLimit = streamInfo.ageLimit'),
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

data class ShortsState(
    val loading: Boolean = false,
    val loadingMore: Boolean = false,
    val videos: List<VideoItem> = emptyList(),
    val message: String? = null,
    val hasMore: Boolean = false,
    val generation: Int = 0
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
        query: String, initial: PaginatedList<SearchItem>, knownIds: Set<String>, blockAi: Boolean
    ): Batch {
        val videos = mutableListOf<VideoItem>()
        val seen = knownIds.toMutableSet()
        var page = initial
        var pages = 0
        while (true) {
            pages++
            for (item in page.items.filterIsInstance<SearchItem.Video>()) {
                val video = item.video
                if (video.id.isNotBlank() && VideoUtils.isShort(video) &&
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

    fun search(topic: String) {
        request?.cancel()
        val token = ++generation
        val query = listOf(topic.trim().take(100), "#shorts")
            .filter { it.isNotBlank() }.joinToString(" ")
        currentQuery = query
        cursor = null
        _state.value = ShortsState(loading = true, generation = token)
        request = viewModelScope.launch {
            try {
                val batch = withTimeout(40000L) {
                    val blockAi = preferences.isBlockAiContentEnabled.first()
                    collectBatch(query, repository.search(query), emptySet(), blockAi)
                }
                if (generation != token) return@launch
                cursor = batch.next
                _state.value = ShortsState(videos = batch.videos, hasMore = batch.next != null,
                    generation = token, message = if (batch.videos.isEmpty()) "No Shorts in this batch." else null)
            } catch (e: TimeoutCancellationException) {
                if (generation == token) _state.value = ShortsState(generation = token, message = "Connection timed out. Try again.")
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                if (generation == token) _state.value = ShortsState(generation = token, message = "Could not load Shorts. Check your connection.")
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
                        old.videos.map { it.id }.toSet(), blockAi)
                }
                if (generation != token) return@launch
                cursor = if (batch.next == next && batch.videos.isEmpty()) null else batch.next
                _state.value = old.copy(videos = old.videos + batch.videos,
                    hasMore = cursor != null, loadingMore = false,
                    message = if (batch.videos.isEmpty()) "No new Shorts in this batch." else null)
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
    Box(Modifier.fillMaxSize().background(Color.Black)
        .statusBarsPadding().navigationBarsPadding().padding(bottom = 52.dp)) {
        when {
            state.loading -> CircularProgressIndicator(Modifier.align(Alignment.Center), color = Color.White)
            state.videos.isEmpty() -> Column(
                Modifier.align(Alignment.Center).padding(24.dp),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Text(state.message ?: "No Shorts found.", color = Color.White)
                if (state.loadingMore) {
                    CircularProgressIndicator(color = Color.White)
                } else if (state.hasMore) {
                    TextButton(onClick = { viewModel.loadMore() }) { Text("Load more Shorts", color = Color.White) }
                }
                TextButton(onClick = { viewModel.search(topic) }, enabled = !state.loadingMore) {
                    Text("Try again", color = Color.White)
                }
            }
            else -> key(state.generation) {
                val pager = rememberPagerState(pageCount = { state.videos.size })
                var playingId by remember { mutableStateOf<String?>(null) }
                LaunchedEffect(pager.currentPage, pager.isScrollInProgress, autoplay, showSearch) {
                    playingId = if (!pager.isScrollInProgress && autoplay && !showSearch) {
                        state.videos.getOrNull(pager.currentPage)?.id
                    } else null
                }
                VerticalPager(
                    state = pager,
                    modifier = Modifier.fillMaxSize(),
                    key = { state.videos[it].id },
                    beyondViewportPageCount = 0
                ) { page ->
                    val video = state.videos[page]
                    val active = page == pager.currentPage && !pager.isScrollInProgress && !showSearch
                    ShortPage(
                        video = video,
                        position = page + 1,
                        total = state.videos.size,
                        active = active && playingId == video.id,
                        viewModel = viewModel,
                        onPlay = { if (active) playingId = video.id },
                        onStop = { if (playingId == video.id) playingId = null },
                        loadMore = if (page == state.videos.lastIndex && state.hasMore) {
                            { viewModel.loadMore() }
                        } else null,
                        loadingMore = state.loadingMore,
                        moreMessage = if (page == state.videos.lastIndex) state.message else null
                    )
                }
            }
        }
        Column(Modifier.align(Alignment.TopCenter).fillMaxWidth()
            .background(Brush.verticalGradient(listOf(Color.Black.copy(alpha = .82f), Color.Transparent)))
            .padding(horizontal = 16.dp, vertical = 8.dp)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween) {
                Text("Shorts", style = MaterialTheme.typography.headlineSmall, color = Color.White)
                Row(verticalAlignment = Alignment.CenterVertically) {
                    TextButton(onClick = { autoplay = !autoplay }) {
                        Text(if (autoplay) "Auto: On" else "Auto: Off", color = Color.White,
                            style = MaterialTheme.typography.labelMedium)
                    }
                    IconButton(onClick = { showSearch = !showSearch }) {
                        Icon(if (showSearch) Icons.Default.Close else Icons.Default.Search,
                            contentDescription = "Search Shorts", tint = Color.White)
                    }
                }
            }
            if (showSearch) {
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(value = topic, onValueChange = { topic = it.take(100) },
                        label = { Text("Search Shorts", color = Color.White) }, singleLine = true,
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
    val context = LocalContext.current
    Box(Modifier.fillMaxSize().background(Color.Black)) {
        if (active) {
            InlineShortPlayer(video, viewModel, onStop)
        } else {
            ThumbnailImage(videoId = video.id, thumbnailUrl = video.thumbnailUrl,
                contentScale = ContentScale.Fit, modifier = Modifier.fillMaxSize())
            Box(Modifier.fillMaxSize().clickable(onClick = onPlay), contentAlignment = Alignment.Center) {
                Surface(color = Color.Black.copy(alpha = .65f), shape = RoundedCornerShape(48.dp)) {
                    Icon(Icons.Default.PlayArrow, contentDescription = "Play Short",
                        tint = Color.White, modifier = Modifier.padding(16.dp).size(40.dp))
                }
            }
        }
        Column(Modifier.align(Alignment.BottomStart).fillMaxWidth()
            .background(Brush.verticalGradient(listOf(Color.Transparent, Color.Black.copy(alpha = .9f))))
            .padding(start = 16.dp, end = 74.dp, top = 34.dp, bottom = 20.dp)) {
            Text(video.uploaderName, color = Color.White,
                style = MaterialTheme.typography.titleMedium, maxLines = 1, overflow = TextOverflow.Ellipsis)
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
                        Text("Load more Shorts")
                    }
                }
            }
        }
        Column(Modifier.align(Alignment.BottomEnd).padding(end = 10.dp, bottom = 22.dp),
            horizontalAlignment = Alignment.CenterHorizontally) {
            IconButton(onClick = {
                val intent = Intent(Intent.ACTION_SEND).apply {
                    type = "text/plain"
                    putExtra(Intent.EXTRA_TEXT, "https://www.youtube.com/shorts/" + video.id)
                }
                context.startActivity(Intent.createChooser(intent, "Share Short"))
            }) {
                Icon(Icons.Default.Share, contentDescription = "Share Short", tint = Color.White)
            }
            Text("Share", color = Color.White, style = MaterialTheme.typography.labelSmall)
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
                error = "Unable to play this Short."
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
                error = "This Short is restricted or its age rating is unavailable."
                return@LaunchedEffect
            }
            if (bundle.isLive || bundle.isUpcoming) {
                loading = false
                error = "This video is not a playable Short."
                return@LaunchedEffect
            }
            val stream = bundle.videoStreams.filter { it.url.startsWith("https://") }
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
            if (stream.isAdaptive) {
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
            error = "Unable to load this Short."
            loading = false
        }
    }
    Box(Modifier.fillMaxSize().background(Color.Black)) {
        VideoPlayerView(player, modifier = Modifier.fillMaxSize())
        Box(Modifier.fillMaxSize().clickable {
            if (ready && error == null) {
                if (ended) { player.seekTo(0); player.play() }
                else if (player.isPlaying) player.pause() else player.play()
            }
        }, contentAlignment = Alignment.Center) {
            when {
                error != null -> Column(Modifier.padding(32.dp),
                    horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(error ?: "", color = Color.White)
                    TextButton(onClick = onStop) { Text("Back to preview", color = Color.White) }
                }
                loading || !ready -> CircularProgressIndicator(color = Color.White)
                !playing || ended -> Icon(Icons.Default.PlayArrow, contentDescription = "Play",
                    tint = Color.White, modifier = Modifier.size(64.dp))
            }
        }
        if (ready && error == null) {
            Row(Modifier.align(Alignment.CenterEnd).padding(end = 8.dp),
                verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = {
                    if (ended) { player.seekTo(0); player.play() }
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
print("YuuZTube Shorts pagination patch applied successfully.")
