import pytest

from pipeline.classify import classify


@pytest.mark.parametrize("title,desc,company_tags,role,must_tags,level", [
    ("Software Engineer, Inference", "vLLM and CUDA kernels", [], "inference", {"inference", "swe", "kernels-compilers"}, "mid"),
    ("Senior ML Infrastructure Engineer", "Ray and Kubernetes", [], "ml-infra", {"ml-infra"}, "senior"),
    ("Staff GPU Kernel Engineer", "", [], "kernels-compilers", {"kernels-compilers"}, "staff+"),
    ("Research Engineer, Pretraining", "Megatron", [], "training", {"training", "research"}, "mid"),
    ("Member of Technical Staff", "", ["ai-lab"], "research", {"research", "swe"}, "mid"),
    ("Member of Technical Staff", "", [], "swe", {"swe"}, "mid"),
    ("Machine Learning Engineer - Open Source", "", [], "applied-ml", {"applied-ml"}, "mid"),
    ("New Grad Software Engineer, 2027", "", [], "swe", {"swe"}, "new-grad"),
    ("Research Intern, LLM Evaluation (Summer 2027)", "", [], "research", {"research"}, "intern"),
    ("Engineering Manager, Model Serving", "", [], "inference", {"inference"}, "management"),
    ("ASIC Verification Engineer", "", [], "hardware", {"hardware"}, "mid"),
    ("Senior Data Engineer", "", [], "data", {"data"}, "senior"),
])
def test_roles(title, desc, company_tags, role, must_tags, level):
    r = classify(title, desc, company_tags)
    assert r["role"] == role
    assert must_tags <= set(r["tags"])
    assert r["level"] == level


def test_description_keywords_need_an_engineering_title():
    sales = classify("Account Executive, Enterprise", "Sell our vLLM-based inference platform")
    assert sales["role"] == "other"
    assert sales["tags"] == [] and sales["ai"] is False


def test_skills_are_extracted():
    r = classify("ML Compiler Engineer", "Write MLIR passes and Triton kernels in C++ and CUDA")
    assert {"MLIR", "Triton", "C++", "CUDA"} <= set(r["skills"])


def test_ray_skill_ignores_x_ray_and_ray_tracing():
    assert "Ray" not in classify("Software Engineer", "medical imaging x-ray devices")["skills"]
    assert "Ray" not in classify("Graphics Engineer", "real-time ray tracing")["skills"]
    assert "Ray" in classify("ML Platform Engineer", "Kubernetes, Ray and Slurm")["skills"]
