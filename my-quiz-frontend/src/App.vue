<script setup>
import { ref, onUnmounted } from 'vue'

const view = ref('home') // 'home', 'organizer', 'participant', 'waiting'
const roomCode = ref('')
const players = ref([])
const isLoading = ref(false)
const errorMessage = ref('')

// Для участника
const participantName = ref('')
const participantCode = ref('')
let ws = null

// --- ОРГАНИЗАТОР ---
const createRoom = async () => {
  isLoading.value = true
  errorMessage.value = ''
  try {
    const response = await fetch('http://127.0.0.1:8000/api/rooms', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    })
    const data = await response.json()
    roomCode.value = data.room_code
    view.value = 'organizer'
    connectWebSocket(data.room_code, 'Organizer')
  } catch (error) {
    errorMessage.value = 'Ошибка сервера. Запущен ли бэкенд?'
  } finally {
    isLoading.value = false
  }
}

// --- УЧАСТНИК ---
const joinRoom = () => {
  if (!participantName.value || !participantCode.value) {
    errorMessage.value = 'Заполните имя и код комнаты'
    return
  }
  isLoading.value = true
  errorMessage.value = ''

  const code = participantCode.value.toUpperCase()
  roomCode.value = code

  // Подключаемся к WebSocket
  ws = new WebSocket(`ws://127.0.0.1:8000/ws/${code}/${participantName.value}`)

  ws.onopen = () => {
    isLoading.value = false
    view.value = 'waiting'
  }

  ws.onmessage = (event) => {
    const data = JSON.parse(event.data)
    if (data.event === "UPDATE_PLAYERS") {
      players.value = data.players.filter(name => name !== 'Organizer')
    }
  }

  ws.onerror = () => {
    isLoading.value = false
    errorMessage.value = 'Не удалось подключиться. Проверьте код комнаты.'
    ws.close()
  }
}

// --- ОБЩИЙ WEBSOCKET ДЛЯ ОРГАНИЗАТОРА ---
const connectWebSocket = (code, name) => {
  ws = new WebSocket(`ws://127.0.0.1:8000/ws/${code}/${name}`)

  ws.onmessage = (event) => {
    const data = JSON.parse(event.data)
    if (data.event === "UPDATE_PLAYERS") {
      players.value = data.players.filter(p => p !== 'Organizer')
    }
  }
}

onUnmounted(() => {
  if (ws) ws.close()
})
</script>

<template>
  <div class="container">
    <h1>QuizMogg</h1>
    <h1>САМЫЙ НИШЕВЫЙ САЙТ 67</h1>

    <!-- ГЛАВНЫЙ ЭКРАН -->
    <div v-if="view === 'home'" class="home-screen">
      <button class="main-btn" @click="view = 'organizer-create'">Я Организатор</button>
      <button class="main-btn secondary" @click="view = 'participant-login'">Я Участник</button>
    </div>

    <!-- ЭКРАН СОЗДАНИЯ (ОРГАНИЗАТОР) -->
    <div v-if="view === 'organizer-create'" class="create-screen">
      <button class="main-btn" @click="createRoom" :disabled="isLoading">
        {{ isLoading ? 'Создание...' : 'Создать игру' }}
      </button>
      <button class="back-btn" @click="view = 'home'">Назад</button>
    </div>

    <!-- ЭКРАН ВХОДА (УЧАСТНИК) -->
    <div v-if="view === 'participant-login'" class="participant-screen">
      <h2>Вход в игру</h2>
      <input v-model="participantName" placeholder="Ваше имя" />
      <input v-model="participantCode" placeholder="Код комнаты" />
      <button class="main-btn" @click="joinRoom" :disabled="isLoading">
        {{ isLoading ? 'Подключение...' : 'Войти' }}
      </button>
      <button class="back-btn" @click="view = 'home'">Назад</button>
    </div>

    <!-- ЭКРАН ОЖИДАНИЯ (УЧАСТНИК) -->
    <div v-if="view === 'waiting'" class="lobby-screen">
      <h2>Вы в комнате {{ roomCode }}</h2>
      <p>Ожидание начала игры...</p>
      <div class="players-list">
        <h3>Игроки ({{ players.length }}):</h3>
        <ul>
          <li v-for="player in players" :key="player">{{ player }}</li>
        </ul>
      </div>
    </div>

    <!-- ЛОББИ (ОРГАНИЗАТОР) -->
    <div v-if="view === 'organizer'" class="lobby-screen">
      <h2>Код комнаты:</h2>
      <div class="room-code">{{ roomCode }}</div>
      <p>Ожидание игроков...</p>
      <div class="players-list">
        <h3>Игроки ({{ players.length }}):</h3>
        <ul>
          <li v-for="player in players" :key="player">{{ player }}</li>
        </ul>
      </div>
    </div>

    <!-- ОШИБКИ -->
    <p v-if="errorMessage" class="error-msg">{{ errorMessage }}</p>
  </div>
</template>

<style scoped>
.container {
  text-align: center;
  font-family: sans-serif;
  margin-top: 50px;
  max-width: 600px;
  margin-left: auto;
  margin-right: auto;
}
.main-btn {
  display: block;
  width: 100%;
  padding: 15px 30px;
  font-size: 20px;
  cursor: pointer;
  background-color: #42b983;
  color: white;
  border: none;
  border-radius: 8px;
  margin-bottom: 15px;
}
.main-btn.secondary {
  background-color: #3498db;
}
.back-btn {
  background: none;
  border: none;
  color: #666;
  cursor: pointer;
  text-decoration: underline;
  margin-top: 10px;
}
.participant-screen input {
  display: block;
  width: 100%;
  padding: 12px;
  margin-bottom: 15px;
  font-size: 18px;
  border: 1px solid #ccc;
  border-radius: 6px;
  box-sizing: border-box;
}
.room-code {
  font-size: 48px;
  font-weight: bold;
  letter-spacing: 5px;
  color: #2c3e50;
  margin: 20px 0;
  background: #f0f0f0;
  display: inline-block;
  padding: 10px 30px;
  border-radius: 10px;
}
.players-list {
  margin-top: 30px;
  background: #f9f9f9;
  padding: 20px;
  border-radius: 10px;
  display: inline-block;
  min-width: 300px;
}
.players-list ul {
  list-style-type: none;
  padding: 0;
}
.players-list li {
  font-size: 18px;
  padding: 5px;
  border-bottom: 1px solid #ddd;
}
.error-msg {
  color: red;
  margin-top: 20px;
}
</style>
