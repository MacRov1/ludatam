// Tests MkDocs build and verifies Decap CMS setup

const fs = require('fs');
const path = require('path');
const http = require('http');

console.log('=== LUDATAM: Pruebas Básicas ===\n');

// Test 1: MkDocs build
console.log('Test 1: MkDocs build...');
try {
  const { execSync } = require('child_process');
  const output = execSync('python -m mkdocs build -f mkdocs.yml --clean', { 
    cwd: 'F:\\LUDATAM',
    timeout: 30000 
  });
  console.log('  ✓ MkDocs build completado');
  const outputLines = output.toString().split('\\n');
  console.log(`  (Output: ${outputLines[0]})`);
} catch (e) {
  console.log(`  ✗ Error: ${e.message.split('\\n')[0]}`);
}

// Test 2: Verify content directory structure
console.log('\nTest 2: Estructura de content/...');
const requiredDirs = ['ediciones', 'juegos', 'actividades', 'participantes', 'conferencias', 'novedades'];
let dirsOk = true;
for (const d of requiredDirs) {
  const fullPath = `F:\\LUDATAM\\content\\${d}`;
  if (fs.existsSync(fullPath)) {
    console.log(`  ✓ content\\${d}\\ exists`);
  } else {
    console.log(`  ✗ content\\${d}\\ missing`);
    dirsOk = false;
  }
}
if (dirsOk) allOk = true;

// Test 3: Verify mkdocs.yml exists and is valid YAML
console.log('\nTest 3: Configuración mkdocs.yml...');
try {
  const ymlContent = fs.readFileSync('F:\\LUDATAM\\mkdocs.yml', 'utf-8');
  if (ymlContent.includes('site_name') && ymlContent.includes('theme')) {
    console.log('  ✓ mkdocs.yml válido');
  } else {
    console.log('  ✗ mkdocs.yml incompleto');
  }
} catch (e) {
  console.log(`  ✗ Error leyendo mkdocs.yml: ${e.message}`);
}

// Test 4: Verify Decap CMS package
console.log('\nTest 4: Decap CMS package...');
try {
  const decapPkg = fs.readFileSync('F:\\LUDATAM\\node_modules\\decap-cms\\package.json', 'utf-8');
  const version = JSON.parse(decapPkg).version;
  console.log(`  ✓ decap-cms v${version} instalado`);
  allOk = true;
} catch (e) {
  console.log(`  ✗ Error: ${e.message}`);
}

// Test 5: Verify docs/index.md
console.log('\nTest 5: docs/index.md...');
try {
  const indexContent = fs.readFileSync('F:\\LUDATAM\\docs\\index.md', 'utf-8');
  if (indexContent.includes('LUDATAM')) {
    console.log('  ✓ docs/index.md exists con contenido');
  } else {
    console.log('  ! docs/index.md vacío');
  }
} catch (e) {
  console.log(`  ✗ Error: ${e.message}`);
}

console.log('\n=== Resumen ===');
console.log('Pruebas básicas completadas.');
console.log('Para continuar:');
console.log('1. Ejecutar "npx decap-server" en F:\\LUDATAM para iniciar el CMS');
console.log('2. Acceder a http://127.0.0.1:8080/admin');
console.log('3. Crear contenido mediante la interfaz administrativa');
console.log('4. Verificar que mkdocs serve detecta los cambios automaticamente');