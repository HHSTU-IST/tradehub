<template>
  <div id="app">
    <header class="bg-white shadow">
      <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div class="flex justify-between items-center py-6">
          <h1 class="text-3xl font-bold text-gray-900">
            <router-link to="/">Trade Hub</router-link>
          </h1>
          <nav class="flex space-x-4">
            <router-link to="/" class="text-gray-600 hover:text-gray-900">Products</router-link>
            <router-link to="/favorites" class="text-gray-600 hover:text-gray-900">Favorites</router-link>
            <router-link to="/cart" class="text-gray-600 hover:text-gray-900">Cart</router-link>
            <router-link to="/orders" class="text-gray-600 hover:text-gray-900">Orders</router-link>
            <router-link to="/coupons" class="text-gray-600 hover:text-gray-900">Coupons</router-link>
            <router-link to="/profile" class="text-gray-600 hover:text-gray-900">Profile</router-link>
            <router-link to="/addresses" class="text-gray-600 hover:text-gray-900">Addresses</router-link>
            <router-link to="/admin-login" class="text-gray-600 hover:text-gray-900">Admin</router-link>
            <router-link to="/scan-login" class="text-gray-600 hover:text-gray-900">Scan Login</router-link>
            <router-link to="/register" class="text-gray-600 hover:text-gray-900">Register</router-link>
          </nav>
        </div>
      </div>
    </header>
    <main class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <router-view />
    </main>
  </div>
</template>

<script setup lang="ts">
// App component
</script>
