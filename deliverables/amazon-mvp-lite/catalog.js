/* Dados fictícios para demonstração; não representam ofertas ou estoque reais. */
/* Reused from r1's accepted unit sf.features.home.catalog-mock.formatBRL. */
function formatBRL(value) {
  return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(value);
}

window.formatBRL = formatBRL;

window.DEMO_CATALOG = [
  { id: 'laptop', name: 'Notebook para trabalho e criação', category: 'Tecnologia', image: 'assets/macbook.webp', alt: 'Notebook em fundo escuro', priceMinor: 799990, note: 'Computadores' },
  { id: 'coffee', name: 'Café solúvel para a pausa do dia', category: 'Alimentos', image: 'assets/coffee.webp', alt: 'Pote de café', priceMinor: 2890, note: 'Mercearia' },
  { id: 'blender', name: 'Mixer compacto para a cozinha', category: 'Casa e cozinha', image: 'assets/blender.webp', alt: 'Mixer de mão', priceMinor: 8990, note: 'Eletroportáteis' },
  { id: 'lipstick', name: 'Kit de maquiagem em tons clássicos', category: 'Beleza', image: 'assets/lipstick.webp', alt: 'Batom vermelho', priceMinor: 3990, note: 'Cuidados pessoais' },
  { id: 'pot', name: 'Panela de inox com tampa de vidro', category: 'Casa e cozinha', image: 'assets/pot.webp', alt: 'Panela de inox', priceMinor: 12990, note: 'Utensílios' },
  { id: 'microwave', name: 'Micro-ondas compacto para o dia a dia', category: 'Casa e cozinha', image: 'assets/microwave.webp', alt: 'Micro-ondas', priceMinor: 59990, note: 'Eletrodomésticos' },
  { id: 'rice', name: 'Arroz para acompanhar suas receitas', category: 'Alimentos', image: 'assets/rice.webp', alt: 'Pacote de arroz', priceMinor: 2990, note: 'Mercearia' },
  { id: 'honey', name: 'Mel para adoçar seus momentos', category: 'Alimentos', image: 'assets/honey.webp', alt: 'Pote de mel', priceMinor: 3290, note: 'Mercearia' },
];
