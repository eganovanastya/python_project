<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()

const hostCode = ref('')
const playerName = ref('')
const playerCode = ref('')
const isCreating = ref(false)
const createError = ref('')

function goToHost() {
  if (!hostCode.value) {
    alert('Введи код комнаты!')
    return
  }
  router.push(`/host/${hostCode.value}`)
}

async function createRoom() {
  isCreating.value = true
  createError.value = ''

  try {
    const response = await fetch('http://127.0.0.1:8000/api/rooms', {
      method: 'POST'
    })

    if (!response.ok) {
      throw new Error('Не удалось создать комнату')
    }

    const data = await response.json()
    // Переходим на экран хоста с новым кодом
    router.push(`/host/${data.room_code}`)
  } catch (error) {
    createError.value = 'Ошибка: убедитесь, что бэкенд запущен'
    console.error(error)
  } finally {
    isCreating.value = false
  }
}

function goToPlayer() {
  if (!playerName.value || !playerCode.value) {
    alert('Введи имя и код комнаты!')
    return
  }
  router.push(`/player/${playerCode.value}/${playerName.value}`)
}
</script>

<template>
  <div class="container">
    <h1>QuizMogg</h1>
    <p class="subtitle">Самый нишевый сайт 67</p>

    <div class="section">
      <h2>Я Организатор</h2>
      <button class="btn create-btn" @click="createRoom" :disabled="isCreating">
        {{ isCreating ? 'Создание...' : '🆕 Создать комнату' }}
      </button>
      <p class="divider">или войдите в существующую:</p>
      <input v-model="hostCode" placeholder="Код комнаты" />
      <button class="btn host-btn" @click="goToHost">Войти</button>
      <p v-if="createError" class="error">{{ createError }}</p>
    </div>

    <div class="section">
      <h2>Я Участник</h2>
      <input v-model="playerName" placeholder="Ваше имя" />
      <input v-model="playerCode" placeholder="Код комнаты" />
      <button class="btn player-btn" @click="goToPlayer">Войти в игру</button>
    </div>
  </div>
</template>

<style scoped>
.container {
  max-width: 400px;
  margin: 50px auto;
  text-align: center;
  font-family: sans-serif;
}
.subtitle {
  color: #888;
  font-size: 14px;
  margin-bottom: 30px;
}
.section {
  margin-bottom: 20px;
  padding: 20px;
  border: 1px solid #eee;
  border-radius: 10px;
}
input {
  width: 100%;
  padding: 10px;
  margin: 5px 0;
  box-sizing: border-box;
  border: 1px solid #ccc;
  border-radius: 5px;
  font-size: 16px;
}
.btn {
  width: 100%;
  padding: 12px;
  margin-top: 10px;
  cursor: pointer;
  color: white;
  border: none;
  border-radius: 5px;
  font-size: 16px;
}
.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.create-btn {
  background-color: #9b59b6;
  font-size: 18px;
}
.host-btn {
  background-color: #42b983;
}
.player-btn {
  background-color: #3498db;
}
.divider {
  color: #888;
  font-size: 14px;
  margin: 15px 0 10px;
}
.error {
  color: #e74c3c;
  font-size: 14px;
  margin-top: 10px;
}
</style>
