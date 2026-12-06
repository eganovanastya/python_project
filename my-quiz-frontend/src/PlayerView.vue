<script setup>
import { ref, onMounted, onUnmounted } from 'vue'

const props = defineProps(['code', 'username'])

const players = ref([])
const isConnected = ref(false)
const errorMessage = ref('')
const currentQuestion = ref(null)
const hasAnswered = ref(false)
const timeLeft = ref(0)
const playerId = ref(null)
const correctOptionId = ref(null)  // <-- НОВОЕ: правильный ответ
const showResults = ref(false)      // <-- НОВОЕ: показывать результаты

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

function submitAnswer(optionId) {
  if (hasAnswered.value || !playerId.value) return

  fetch(`http://127.0.0.1:8000/api/rooms/${props.code}/answers`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      player_id: playerId.value,
      question_id: currentQuestion.value.question_id,
      option_id: optionId
    })
  })
  .then(response => {
    if (response.ok) {
      hasAnswered.value = true
    } else {
      console.error('Ошибка при отправке ответа')
    }
  })
  .catch(err => console.error(err))
}

// --- НОВАЯ ФУНКЦИЯ: определить класс кнопки ---
function getOptionClass(option) {
  if (!showResults.value) {
    return 'option-btn'
  }

  // Показываем результаты
  if (option.id === correctOptionId.value) {
    return 'option-btn correct'  // Правильный ответ — зелёный
  }
  if (hasAnswered.value && option.id === selectedOptionId.value) {
    return 'option-btn wrong'  // Выбранный неправильный — красный
  }
  return 'option-btn'
}
// ---------------------------------------------

const selectedOptionId = ref(null)  // <-- НОВОЕ: какой вариант выбрал игрок

function connectToServer() {
  const wsUrl = `ws://127.0.0.1:8000/ws/${props.code}/${props.username}`
  ws = new WebSocket(wsUrl)

  ws.onopen = () => {
    isConnected.value = true
    errorMessage.value = ''
  }

  ws.onmessage = (event) => {
    const data = JSON.parse(event.data)
    console.log('Получили событие:', data.event, data)

    if (data.event === 'PLAYER_ID') {
      playerId.value = data.player_id
    }

    if (data.event === 'UPDATE_PLAYERS') {
      players.value = data.players
    }

    if (data.event === 'GAME_STARTED' || data.event === 'NEXT_QUESTION') {
      currentQuestion.value = data.question
      hasAnswered.value = false
      showResults.value = false
      correctOptionId.value = null
      selectedOptionId.value = null
      startTimer(data.question.ends_at)
    }

    if (data.event === 'GAME_STATE') {
      currentQuestion.value = data.question
      hasAnswered.value = data.has_answered || false
      showResults.value = false
      correctOptionId.value = null
      selectedOptionId.value = null
      startTimer(data.question.ends_at)
    }

    if (data.event === 'TIME_UP') {
      timeLeft.value = 0
      if (timerInterval) clearInterval(timerInterval)
      correctOptionId.value = data.correct_option_id  // <-- НОВОЕ
      showResults.value = true  // <-- НОВОЕ: показываем результаты
    }

    if (data.event === 'GAME_FINISHED') {
      currentQuestion.value = null
      showResults.value = false
      correctOptionId.value = null
      if (timerInterval) clearInterval(timerInterval)
    }
  }

  ws.onerror = () => {
    errorMessage.value = 'Не удалось подключиться к серверу.'
  }

  ws.onclose = (event) => {
    isConnected.value = false
    if (event.code === 4004) errorMessage.value = 'Комната не найдена.'
    else if (event.code === 4005) errorMessage.value = 'Игрок уже есть.'
    else if (event.code === 4007) errorMessage.value = 'Игра завершена.'
  }
}
</script>

<template>
  <div class="container">
    <h1>Комната: {{ code }}</h1>
    <h2>Привет, {{ username }}!</h2>

    <div v-if="!isConnected && !errorMessage">
      <p>Подключение...</p>
    </div>

    <div v-if="errorMessage" class="error">
      <p>{{ errorMessage }}</p>
      <button @click="connectToServer">Попробовать снова</button>
    </div>

    <div v-if="isConnected && !errorMessage && !currentQuestion">
      <h3>Игроки в комнате ({{ players.length }}):</h3>
      <ul>
        <li v-for="player in players" :key="player">{{ player }}</li>
      </ul>
      <p class="hint">Ждём, пока организатор начнёт игру...</p>
    </div>

    <div v-if="currentQuestion" class="question-screen">
      <p class="question-number">Вопрос {{ currentQuestion.number }}</p>
      <div class="timer">Осталось: {{ timeLeft }} сек</div>
      <h2 class="question-text">{{ currentQuestion.text }}</h2>
      <div class="options">
        <button
          v-for="option in currentQuestion.options"
          :key="option.id"
          :class="getOptionClass(option)"
          :disabled="hasAnswered || showResults"
          @click="selectedOptionId = option.id; submitAnswer(option.id)"
        >
          {{ option.text }}
        </button>
      </div>
      <p v-if="hasAnswered && !showResults" class="success-msg">✅ Ответ принят! Ждём остальных...</p>
      <p v-if="showResults" class="results-msg">
        ⏱ Время вышло! Правильный ответ подсвечен зелёным.
      </p>
    </div>
  </div>
</template>

<style scoped>
.container { text-align: center; font-family: sans-serif; max-width: 500px; margin: 50px auto; padding: 20px; border: 1px solid #eee; border-radius: 10px; }
ul { list-style: none; padding: 0; }
li { padding: 8px; border-bottom: 1px solid #eee; font-size: 18px; }
.hint { color: #888; margin-top: 20px; }
.error { color: red; }
button { padding: 10px 20px; font-size: 16px; cursor: pointer; background-color: #3498db; color: white; border: none; border-radius: 6px; }
.question-screen { margin-top: 20px; }
.question-number { color: #888; font-size: 14px; margin-bottom: 10px; }
.question-text { font-size: 24px; margin-bottom: 30px; }
.timer { font-size: 20px; color: #555; margin-bottom: 20px; }
.options { display: flex; flex-direction: column; gap: 10px; }
.option-btn { padding: 15px; font-size: 18px; cursor: pointer; background-color: #f0f0f0; border: 2px solid #ddd; border-radius: 8px; transition: background-color 0.2s; color: #333; }
.option-btn:hover:not(:disabled) { background-color: #e0e0e0; border-color: #3498db; }
.option-btn:disabled { cursor: not-allowed; opacity: 0.6; }
.option-btn.correct { background-color: #42b983; color: white; border-color: #42b983; }
.option-btn.wrong { background-color: #e74c3c; color: white; border-color: #e74c3c; }
.success-msg { margin-top: 20px; color: #42b983; font-weight: bold; font-size: 18px; }
.results-msg { margin-top: 20px; color: #f39c12; font-weight: bold; font-size: 18px; }
</style>
