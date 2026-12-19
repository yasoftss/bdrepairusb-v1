import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import shutil
import tempfile
import unittest

from repositorio import MARCADOR_ROOT, detectar_repo, anclar_repo, RUTA_INDICE, RUTA_MAPEOS
import indice

class TestFirmwareIndexing(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="test_repo_")
        # Crear marcador .bdsolutions_root
        with open(os.path.join(self.test_dir, MARCADOR_ROOT), "w") as f:
            f.write("repo test")
        
        # 1. Archivo herramienta directamente en la raíz
        with open(os.path.join(self.test_dir, "Flash_Drive_Tester_v1.14.exe"), "wb") as f:
            f.write(b"MZ_fake_exe_root")
        
        # 2. Carpeta oculta (.git) con ejecutables que deben ignorarse
        git_dir = os.path.join(self.test_dir, ".git", "hooks")
        os.makedirs(git_dir, exist_ok=True)
        with open(os.path.join(git_dir, "ignored_hook.exe"), "wb") as f:
            f.write(b"MZ_ignored")
            
        # 3. Subcarpeta con familia conocida
        phison_dir = os.path.join(self.test_dir, "Phison", "MPALL_v3.72")
        os.makedirs(phison_dir, exist_ok=True)
        with open(os.path.join(phison_dir, "MPALL_F1_9000_v372_00.exe"), "wb") as f:
            f.write(b"MZ_phison")
            
        # 4. Subcarpeta anidada genérica con nombre de familia en subnivel
        multi_dir = os.path.join(self.test_dir, "Coleccion_Herramientas", "Alcor Micro", "AlcorMP")
        os.makedirs(multi_dir, exist_ok=True)
        with open(os.path.join(multi_dir, "AlcorMP_130205.rar"), "wb") as f:
            f.write(b"RAR_alcor")

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_detector_repo(self):
        repo = detectar_repo(self.test_dir)
        self.assertTrue(repo.anclado)
        self.assertTrue(repo.marcador)
        self.assertEqual(os.path.abspath(self.test_dir), repo.ruta)

    def test_escanear_repositorio_incluye_raiz(self):
        herramientas, mapeos = indice.escanear_repositorio(self.test_dir)
        nombres = [h["nombre"] for h in herramientas]
        
        # Debe incluir el ejecutable de la RAÍZ (Bug solucionado)
        self.assertIn("Flash_Drive_Tester_v1.14.exe", nombres, "El archivo de la raíz no fue indexado")
        
        # Debe incluir herramientas de subcarpetas
        self.assertIn("MPALL_F1_9000_v372_00.exe", nombres)
        self.assertIn("AlcorMP_130205.rar", nombres)
        
        # NO debe incluir el marcador .bdsolutions_root
        self.assertNotIn(MARCADOR_ROOT, nombres)
        
        # NO debe incluir archivos dentro de carpetas ocultas (.git)
        self.assertNotIn("ignored_hook.exe", nombres)
        
        # Verificar familias inferidas
        h_raiz = next(h for h in herramientas if h["nombre"] == "Flash_Drive_Tester_v1.14.exe")
        self.assertEqual(h_raiz["familia"], "", "Un archivo en la raíz no debe usar su nombre como familia")
        self.assertNotIn("Flash_Drive_Tester_v1.14.exe", mapeos)
        h_phison = next(h for h in herramientas if h["nombre"] == "MPALL_F1_9000_v372_00.exe")
        self.assertEqual(h_phison["familia"], "Phison")
        
        h_alcor = next(h for h in herramientas if h["nombre"] == "AlcorMP_130205.rar")
        self.assertEqual(h_alcor["familia"], "Alcor")

    def test_buscar_y_filtrar(self):
        herramientas, _ = indice.escanear_repositorio(self.test_dir)
        phison_list = indice.indice_por_controlador(herramientas, "Phison")
        self.assertEqual(len(phison_list), 1)
        self.assertEqual(phison_list[0]["nombre"], "MPALL_F1_9000_v372_00.exe")
        
        busq = indice.buscar_herramientas(herramientas, "tester")
        self.assertEqual(len(busq), 1)
        self.assertEqual(busq[0]["nombre"], "Flash_Drive_Tester_v1.14.exe")

if __name__ == "__main__":
    unittest.main()
