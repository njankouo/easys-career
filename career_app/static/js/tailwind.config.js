// Configuration Tailwind d'EasyCareer (site public, connexion, espace utilisateur).
// Recompiler après toute modification des gabarits :
//   npx tailwindcss@3 -i ./static/src/entree.css -o ./static/css/easycareer.css --minify
module.exports = {
  content: [
    './templates/**/*.html',
    './**/templates/**/*.html',
    './accueil.html',
    './connexion.html',
    './espace.html',
    './inscription.html',
  ],
  theme: {
    extend: {
      fontFamily: {
        titre: ['"Bricolage Grotesque"', 'system-ui', 'sans-serif'],
        sans: ['"Instrument Sans"', 'system-ui', 'sans-serif'],
      },
      colors: {
        encre: '#17262A',
        gris: { DEFAULT: '#5D6B6D', clair: '#98A5A6', trait: '#E7E3DC' },
        papier: '#FFFDF9',
        creme: '#F6F2EA',
        ok: '#2F7A55',
        manque: '#C2553F',
      },
      boxShadow: {
        feuille: '0 1px 1px rgba(0,0,0,.06), 0 28px 56px -28px rgba(0,0,0,.45)',
        pose: '0 1px 1px rgba(23,38,42,.05), 0 14px 32px -20px rgba(23,38,42,.35)',
        carte: '0 1px 2px rgba(23,38,42,.04), 0 8px 24px -16px rgba(23,38,42,.18)',
      },
    },
  },
};
