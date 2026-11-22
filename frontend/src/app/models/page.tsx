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
        lede="Choose glass-box models that explain themselves, black boxes explained after the fact, or both. Comparing the two is the point."
      />
      <StudioSteps current="/models" />
      <ModelPicker />
    </>
  )
}
