import type { Metadata } from "next"

import { PageHeader } from "@/components/kit/page-header"
import { StudioSteps } from "@/components/studio/steps"

import { ModelPicker } from "./model-picker"

export const metadata: Metadata = {
  title: "Models & explainers",
  description: "Choose interpretable models, black boxes explained with SHAP and LIME, or both.",
}

export default function ModelsPage() {
  return (
    <>
      <PageHeader
        title="Models & explainers"
        lede="A model is a way of learning patterns from a table. Choose the models you want to compare, then set how many times to repeat the experiment."
      />
      <StudioSteps current="/models" />
      <ModelPicker />
    </>
  )
}
