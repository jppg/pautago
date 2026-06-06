// Global state
const state = {
  songs: [],
  currentSong: null,
  songHtml: '',
  uniqueChords: [],
  scrollLines: 3 // how many lines each ↑/↓ click moves the lyrics
};

// DOM elements
const searchBox = document.getElementById('searchBox');
const searchDropdown = document.getElementById('searchDropdown');
const welcomeScreen = document.getElementById('welcomeScreen');
const musicView = document.getElementById('musicView');
const chordsBar = document.getElementById('chordsBar');
const lyricsContainer = document.getElementById('lyricsContainer');
const btnUp = document.getElementById('btnUp');
const btnDown = document.getElementById('btnDown');
const scrollSlider = document.getElementById('scrollSlider');
const sliderValue = document.getElementById('sliderValue');

// Initialize
document.addEventListener('DOMContentLoaded', () => {
  loadSongs();
  setupEventListeners();
});

async function loadSongs() {
  try {
    const response = await fetch('musics/songs-index.json');
    if (!response.ok) throw new Error('Failed to load songs index');
    state.songs = await response.json();
    console.log(`✅ Loaded ${state.songs.length} song(s)`);
  } catch (error) {
    console.error('❌ Error loading songs:', error);
    searchBox.placeholder = 'Erro ao carregar músicas';
  }
}

function setupEventListeners() {
  // Search
  searchBox.addEventListener('input', debounce(handleSearch, 300));
  searchBox.addEventListener('blur', () => {
    setTimeout(() => {
      searchDropdown.classList.remove('active');
    }, 150);
  });

  // Slider — number of lines moved per ↑/↓ click
  scrollSlider.addEventListener('input', (e) => {
    state.scrollLines = parseInt(e.target.value);
    sliderValue.textContent = `${state.scrollLines} linha${state.scrollLines > 1 ? 's' : ''}`;
  });

  // Navigation buttons
  btnUp.addEventListener('click', scrollUp);
  btnDown.addEventListener('click', scrollDown);

  // Keyboard shortcuts
  document.addEventListener('keydown', (e) => {
    if (state.currentSong) {
      if (e.key === 'ArrowUp' || e.key === 'w' || e.key === 'W') {
        e.preventDefault();
        scrollUp();
      } else if (e.key === 'ArrowDown' || e.key === 's' || e.key === 'S') {
        e.preventDefault();
        scrollDown();
      }
    }
  });
}

function handleSearch(e) {
  const query = e.target.value.toLowerCase().trim();

  if (!query) {
    searchDropdown.classList.remove('active');
    return;
  }

  const results = state.songs.filter(
    (song) =>
      song.title.toLowerCase().includes(query) ||
      song.artist.toLowerCase().includes(query)
  );

  if (results.length === 0) {
    searchDropdown.innerHTML = '<div class="search-item">Nenhuma música encontrada</div>';
  } else {
    searchDropdown.innerHTML = results
      .map(
        (song) =>
          `<div class="search-item" onclick="selectSong('${song.file}')">
        <div class="search-item-title">${song.title}</div>
        <div class="search-item-artist">${song.artist}</div>
      </div>`
      )
      .join('');
  }

  searchDropdown.classList.add('active');
}

async function selectSong(filename) {
  try {
    // Load music HTML
    const response = await fetch(`musics/${filename}`);
    if (!response.ok) throw new Error('Failed to load music');

    const html = await response.text();
    const parser = new DOMParser();
    const doc = parser.parseFromString(html, 'text/html');

    // Extract content
    const container = doc.querySelector('.music-container');
    const title = container.querySelector('h1').textContent;
    const artist = container.querySelector('.artist').textContent;
    const contentDiv = container.querySelector('.song-content');

    // Keep the monospace song body verbatim (chords already wrapped in
    // .chord-inline spans, alignment preserved) and the distinct chords.
    state.songHtml = contentDiv ? contentDiv.innerHTML : '';
    state.uniqueChords = Array.from(
      container.querySelectorAll('.unique-chords .chord')
    ).map((el) => el.textContent);

    // Update state
    state.currentSong = { title, artist, filename };

    // Update UI
    searchBox.value = '';
    searchDropdown.classList.remove('active');
    welcomeScreen.style.display = 'none';
    musicView.style.display = 'flex';

    // Render content
    renderSong();

    console.log(`✅ Loaded: ${title} by ${artist}`);
  } catch (error) {
    console.error('❌ Error loading song:', error);
    alert('Erro ao carregar música');
  }
}

function updateChordsBar() {
  chordsBar.innerHTML = state.uniqueChords
    .map((chord) => `<span class="chord">${chord}</span>`)
    .join('');
}

function renderSong() {
  lyricsContainer.innerHTML =
    `<h1>${state.currentSong.title}</h1>` +
    `<p class="artist">${state.currentSong.artist}</p>` +
    `<div class="song-content">${state.songHtml}</div>`;
  lyricsContainer.scrollTop = 0;
  updateChordsBar();
}

// One rendered line height of the monospace song body, in px.
function lineHeightPx() {
  const content = lyricsContainer.querySelector('.song-content');
  if (!content) return 32;
  const lh = parseFloat(getComputedStyle(content).lineHeight);
  return Number.isFinite(lh) ? lh : 32;
}

function moveLyrics(directionSign) {
  if (!state.currentSong) return;
  lyricsContainer.scrollBy({
    top: directionSign * lineHeightPx() * state.scrollLines,
    behavior: 'smooth'
  });
}

function scrollUp() {
  moveLyrics(-1);
}

function scrollDown() {
  moveLyrics(1);
}

// Utility: Debounce function
function debounce(func, wait) {
  let timeout;
  return function executedFunction(...args) {
    const later = () => {
      clearTimeout(timeout);
      func(...args);
    };
    clearTimeout(timeout);
    timeout = setTimeout(later, wait);
  };
}
