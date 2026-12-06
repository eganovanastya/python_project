<script setup>
import { ref, onMounted, onUnmounted } from 'vue'

const props = defineProps(['code'])

const players = ref([])
const isConnected = ref(false)
const errorMessage = ref('')
const currentQuestion = ref(null)
const timeLeft = ref(0)
const gameStarted = ref(false)

let ws = null
let timerInterval = null

onMounted(() => {
  connectToServer()
})

onUnmounted(() => {
  if (ws) ws.close()
  if (timerInterval) clearInterval(timerInterval)
})

function startTimer(endsAt) {
  if (timerInterval) clearInterval(timerInterval)
  const endTime = new Date(endsAt).getTime()
  const updateTimer = () => {
    const now = Date.now()
    const diff = Math.ceil((endTime - now) / 1000)
    if (diff <= 0) {
      timeLeft.value = 0
      clearInterval(timerInterval)
    } else {
      timeLeft.value = diff
    }
  }
  updateTimer()
  timerInterval = setInterval(updateTimer, 1000)
}

function startGame() {
  fetch(`http://127.0.0.1:8000/api/rooms/${props.code}/start`, {
    method: 'POST'
  })
  .then(response => {
    if (!response.ok) {
      console.error('Ошибка при запуске игры')
    }
  })
  .catch(err => console.error(err))
}

function nextQuestion() {
  fetch(`http://127.0.0.1:8000/api/rooms/${props.code}/next`, {
    method: 'POST'
  })
  .then(response => {
    if (!response.ok) {
      console.error('Ошибка при переходе к следующему вопросу')
    }
  })
  .catch(err => console.error(err))
}

function connectToServer() {
  const wsUrl = `ws://127.0.0.1:8000/ws/${props.code}/Host`
  ws = new WebSocket(wsUrl)

  ws.onopen = () => {
    isConnected.value = true
    errorMessage.value = ''
  }

  ws.onmessage = (event) => {
    const data = JSON.parse(event.data)
    console.log('Хост получил событие:', data.event, data)

    if (data.event === 'UPDATE_PLAYERS') {
      players.value = data.players.filter(p => p !== 'Host')
    }

    if (data.event === 'GAME_STARTED' || data.event === 'NEXT_QUESTION') {
      currentQuestion.value = data.question
      gameStarted.value = true
      startTimer(data.question.ends_at)
    }

    if (data.event === 'TIME_UP') {
      timeLeft.value = 0
      if (timerInterval) clearInterval(timerInterval)
    }

    if (data.event === 'GAME_FINISHED') {
      currentQuestion.value = null
      gameStarted.value = false
      if (timerInterval) clearInterval(timerInterval)
    }
  }

  ws.onerror = () => {
    errorMessage.value = 'Не удалось подключиться к серверу.'
  }

  ws.onclose = (event) => {
    isConnected.value = false
    if (event.code === 4004) errorMessage.value = 'Комната не найдена.'
    else if (event.code === 4007) errorMessage.value = 'Игра завершена.'
  }
}
</script>

<template>
  <div class="container">
    <h1>Комната: {{ code }}</h1>
    <h2>Панель организатора</h2>

    <div v-if="!isConnected && !errorMessage">
      <p>Подключение...</p>
    </div>

    <div v-if="errorMessage" class="error">
      <p>{{ errorMessage }}</p>
      <button @click="connectToServer">Попробовать снова</button>
    </div>

    <div v-if="isConnected && !errorMessage">
      <div class="players-section">
        <h3>Игроки ({{ players.length }}):</h3>
        <ul>
          <li v-for="player in players" :key="player">{{ player }}</li>
        </ul>
      </div>

      <div class="controls">
        <button
          v-if="!gameStarted"
          @click="startGame"
          class="start-btn"
        >
          🚀 Начать игру
        </button>
        <button
          v-if="gameStarted"
          @click="nextQuestion"
          class="next-btn"
        >
          ➡️ Следующий вопрос
        </button>
      </div>

      <div v-if="currentQuestion" class="question-preview">
        <p class="question-number">Вопрос {{ currentQuestion.number }}</p>
        <h3 class="question-text">{{ currentQuestion.text }}</h3>
        <div class="timer">⏱ {{ timeLeft }} сек</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.container {
  text-align: center;
  font-family: sans-serif;
  max-width: 600px;
  margin: 50px auto;
  padding: 20px;
  border: 1px solid #eee;
  border-radius: 10px;
}
ul { list-style: none; padding: 0; }
li { padding: 8px; border-bottom: 1px solid #eee; font-size: 18px; }
.error { color: red; }
button {
  padding: 10px 20px;
  font-size: 16px;
  cursor: pointer;
  background-color: #3498db;
  color: white;
  border: none;
  border-radius: 6px;
  margin: 10px;
}
.players-section {
  margin: 20px 0;
  padding: 15px;
  background: #f9f9f9;
  border-radius: 8px;
}
.controls { margin: 20px 0; }
.start-btn {
  background-color: #42b983;
  font-size: 20px;
  padding: 15px 30px;
}
.next-btn {
  background-color: #f39c12;
  font-size: 20px;
  padding: 15px 30px;
}
.question-preview {
  margin-top: 20px;
  padding: 15px;
  background: #f0f0f0;
  border-radius: 8px;
}
.question-number { color: #888; font-size: 14px; margin-bottom: 10px; }
.question-text { font-size: 20px; margin-bottom: 15px; }
.timer { font-size: 24px; color: #555; }
</style>
