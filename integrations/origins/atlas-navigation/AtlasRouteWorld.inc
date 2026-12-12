#include "AtlasRoutePresentation.h"
#include <array>

namespace
{
void RenderAtlasRouteWorld()
{
	auto* actor = CPythonPlayer::Instance().NEW_GetMainActorPtr();
	auto& background = CPythonBackground::Instance();
	if (!atlas_presentation::IsWalking(actor) || !background.IsMapReady())
		return;

	TPixelPosition position;
	actor->NEW_GetPixelPosition(&position);
	float x = position.x, y = position.y;
	float nextArrow = 110.0f;
	constexpr float spacing = 155.0f;
	constexpr float viewDistance = 2800.0f;
	struct Vertex { float x, y, z; DWORD color; };
	std::array<Vertex, 480> vertices;
	std::size_t count = 0;
	auto vertex = [&](float px, float py, DWORD color)
	{
		vertices[count++] = {px, -py, background.GetHeight(px, py) + 7.0f, color};
	};
	auto arrow = [&](float cx, float cy, float dx, float dy, float length, float width,
		float inset, DWORD tipColor, DWORD edgeColor)
	{
		const float tipX = cx + dx * length, tipY = cy + dy * length;
		const float rearX = cx - dx * length * 0.7f, rearY = cy - dy * length * 0.7f;
		const float notchX = rearX + dx * inset, notchY = rearY + dy * inset;
		vertex(tipX, tipY, tipColor);
		vertex(rearX - dy * width, rearY + dx * width, edgeColor);
		vertex(notchX, notchY, edgeColor);
		vertex(tipX, tipY, tipColor);
		vertex(notchX, notchY, edgeColor);
		vertex(rearX + dy * width, rearY - dx * width, edgeColor);
	};

	for (std::size_t i = atlas_presentation::next;
		i < atlas_presentation::waypoints.size() && nextArrow <= viewDistance &&
		count + 12 <= vertices.size(); ++i)
	{
		const auto point = atlas_presentation::waypoints[i];
		const float sx = static_cast<float>(point.x) - x;
		const float sy = static_cast<float>(point.y) - y;
		const float length = std::sqrt(sx * sx + sy * sy);
		if (length > 0.01f)
		{
			const float dx = sx / length, dy = sy / length;
			for (float distance = nextArrow; distance < length && count + 12 <= vertices.size();
				distance += spacing)
			{
				const float px = x + dx * distance, py = y + dy * distance;
				const float ax = px - position.x, ay = py - position.y;
				if (ax * ax + ay * ay > viewDistance * viewDistance)
					break;
				arrow(px, py, dx, dy, 34.0f, 24.0f, 20.0f, 0xd02d1b10, 0xb02d1b10);
				arrow(px, py, dx, dy, 28.0f, 17.0f, 15.0f, 0xf0e5bb69, 0xb88e5829);
				nextArrow = distance + spacing;
			}
			nextArrow -= length;
			if (nextArrow < 0.0f)
				break;
		}
		x = static_cast<float>(point.x);
		y = static_cast<float>(point.y);
	}
	if (!count)
		return;

	auto& state = STATEMANAGER;
	D3DXMATRIX world;
	D3DXMatrixIdentity(&world);
	state.SaveTransform(D3DTS_WORLD, &world);
	state.SaveTexture(0, nullptr);
	state.SaveTexture(1, nullptr);
	state.SaveTextureStageState(0, D3DTSS_COLOROP, D3DTOP_SELECTARG1);
	state.SaveTextureStageState(0, D3DTSS_COLORARG1, D3DTA_DIFFUSE);
	state.SaveTextureStageState(0, D3DTSS_ALPHAOP, D3DTOP_SELECTARG1);
	state.SaveTextureStageState(0, D3DTSS_ALPHAARG1, D3DTA_DIFFUSE);
	state.SaveTextureStageState(1, D3DTSS_COLOROP, D3DTOP_DISABLE);
	state.SaveRenderState(D3DRS_ALPHABLENDENABLE, TRUE);
	state.SaveRenderState(D3DRS_SRCBLEND, D3DBLEND_SRCALPHA);
	state.SaveRenderState(D3DRS_DESTBLEND, D3DBLEND_INVSRCALPHA);
	state.SaveRenderState(D3DRS_ZENABLE, D3DZB_TRUE);
	state.SaveRenderState(D3DRS_ZWRITEENABLE, FALSE);
	state.SaveRenderState(D3DRS_LIGHTING, FALSE);
	state.SaveRenderState(D3DRS_CULLMODE, D3DCULL_NONE);
	state.SaveVertexShader(nullptr);
	state.SavePixelShader(nullptr);
	state.SaveFVF(D3DFVF_XYZ | D3DFVF_DIFFUSE);
	state.DrawPrimitiveUP(D3DPT_TRIANGLELIST, static_cast<UINT>(count / 3), vertices.data(), sizeof(Vertex));
	state.RestoreFVF();
	state.RestorePixelShader();
	state.RestoreVertexShader();
	state.RestoreRenderState(D3DRS_CULLMODE);
	state.RestoreRenderState(D3DRS_LIGHTING);
	state.RestoreRenderState(D3DRS_ZWRITEENABLE);
	state.RestoreRenderState(D3DRS_ZENABLE);
	state.RestoreRenderState(D3DRS_DESTBLEND);
	state.RestoreRenderState(D3DRS_SRCBLEND);
	state.RestoreRenderState(D3DRS_ALPHABLENDENABLE);
	state.RestoreTextureStageState(1, D3DTSS_COLOROP);
	state.RestoreTextureStageState(0, D3DTSS_ALPHAARG1);
	state.RestoreTextureStageState(0, D3DTSS_ALPHAOP);
	state.RestoreTextureStageState(0, D3DTSS_COLORARG1);
	state.RestoreTextureStageState(0, D3DTSS_COLOROP);
	state.RestoreTexture(1);
	state.RestoreTexture(0);
	state.RestoreTransform(D3DTS_WORLD);
}
}
