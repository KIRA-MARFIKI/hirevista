/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./templates/**/*.{html,js}",
    "../accounts/templates/**/*.{html,js}",
    "../users/templates/**/*.{html,js}",
    "../admins/templates/**/*.{html,js}",
  ],
  theme: {
    extend: {},
  },
  plugins: [],
}
